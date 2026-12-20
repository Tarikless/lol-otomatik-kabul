"""Simgeler: Data Dragon'dan arka planda indirilir, Pillow ile boyutlanır, tkinter görüntüsü olarak saklanır."""
from __future__ import annotations

import queue
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageOps, ImageTk


class IconCache:
    def __init__(self, root, gamedata):
        self.root = root
        self.gd = gamedata
        self._imgs: dict[tuple, ImageTk.PhotoImage] = {}
        self._pending: dict[tuple, list[Callable[[], None]]] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=6)
        self._done: "queue.Queue[tuple]" = queue.Queue()
        self._poll()

    def _poll(self):
        todo = []  # aynı yenileme bu turda bir kez çalışsın (sekme onlarca kez baştan çizilmesin)
        while not self._done.empty():
            path_key = self._done.get_nowait()
            with self._lock:
                cbs = self._pending.pop(path_key, [])
            for cb in cbs:
                if cb not in todo:
                    todo.append(cb)
        for cb in todo:
            try:
                cb()
            except Exception:  # bileşen kapanmış olabilir
                pass
        self.root.after(120, self._poll)

    def get(self, kind: str, file: str, size: int, gray: bool = False, round_: bool = False,
            on_ready: Callable[[], None] | None = None):
        """Hazırsa görüntü, değilse None (indirme başlar, bitince on_ready çağrılır)."""
        key = (kind, file, size, gray, round_)
        if key in self._imgs:
            return self._imgs[key]
        path = self.gd.cache / "img" / kind / file.replace("/", "_")
        if path.exists():
            try:
                img = self._make(path, size, gray, round_)
            except OSError:
                return None
            self._imgs[key] = img
            return img
        pkey = (kind, file)
        with self._lock:
            first = pkey not in self._pending
            self._pending.setdefault(pkey, [])
            if on_ready and on_ready not in self._pending[pkey]:
                self._pending[pkey].append(on_ready)
        if first:
            def work():
                try:
                    self.gd.icon_path(kind, file)
                except Exception:
                    pass
                self._done.put(pkey)
            self._pool.submit(work)
        return None

    @staticmethod
    def _make(path, size: int, gray: bool, round_: bool):
        im = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
        if gray:
            a = im.getchannel("A")
            im = ImageOps.grayscale(im).convert("RGBA")
            im = ImageEnhance.Brightness(im).enhance(0.55)
            im.putalpha(a)
        if round_:
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
            im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
        return ImageTk.PhotoImage(im)
