"""LoL Otomatik Kabul — şampiyon seçimi asistanı penceresi."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path

import i18n
import livegame
import settings as settings_mod
from applog import FileLog
from accepter import AutoAccepter
from gamedata import GameData, GameDataError
from opgg import Opgg
from ui import theme as T
from ui.champs_tab import ChampsTab
from ui.icons import IconCache
from ui.main_tab import MainTab
from ui.runes_tab import RunesTab
from ui.widgets import FlatButton, ScrollFrame, label


def worker(acc: AutoAccepter, out: "queue.Queue", stop: threading.Event):
    while not stop.is_set():
        try:
            acc.tick()
        except Exception as e:  # beklenmeyen hata pencereyi öldürmesin
            acc.snapshot.status = f"Hata: {e}"
            acc.log(f"HATA {type(e).__name__}: {e}")
        out.put(acc.snapshot)
        stop.wait(0.5 if acc.snapshot.phase == "ChampSelect" else 1.0)


class Ctx:
    """Sekmelerin paylaştığı her şey."""

    def __init__(self, app: "App"):
        self.app = app
        self.root = app.root
        self.settings = app.settings
        self.gd: GameData | None = None
        self.icons: IconCache | None = None
        self.opgg = app.opgg
        self.acc = app.acc
        self._results: "queue.Queue" = queue.Queue()
        self._poll()

    def t(self, key, **kw):
        return i18n.t(key, self.settings.lang, **kw)

    def pct(self, v: float) -> str:
        return f"%{v:.1f}".replace(".", ",") if self.settings.lang == "tr" else f"{v:.1f}%"

    def games(self, n: int) -> str:
        return self.t("games", n=f"{n:,}".replace(",", "." if self.settings.lang == "tr" else ","))

    def save(self):
        settings_mod.save(self.settings, self.app.settings_path)

    def open_runes(self, cid, lane=None):
        self.app.show_tab("runes")
        self.app.runes_tab.open(cid, lane)

    def run_bg(self, fn, done, error=None):
        """fn'yi arka planda çalıştırır; sonucu (hata olursa `error`u) pencere iş parçacığında done'a verir."""
        def work():
            try:
                r = fn()
            except Exception:
                r = error
            self._results.put((done, r))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        while not self._results.empty():
            done, r = self._results.get_nowait()
            try:
                done(r)
            except tk.TclError:
                pass
        self.root.after(100, self._poll)


class App:
    def __init__(self, root: tk.Tk, settings_path: Path | None = None, acc: AutoAccepter | None = None,
                 opgg: Opgg | None = None, gamedata_factory=None, start_worker: bool = True):
        self.root = root
        self.settings_path = settings_path or settings_mod.default_path()
        self.settings = settings_mod.load(self.settings_path)
        self.opgg = opgg or Opgg()
        self.acc = acc or AutoAccepter(settings=self.settings, opgg=self.opgg)
        self.acc.settings = self.settings
        self.acc.log = FileLog(self.settings_path.parent / "log.txt")
        self.gamedata_factory = gamedata_factory or (lambda lang: GameData(self.settings_path.parent / "cache", lang))
        self.ctx = Ctx(self)
        self.messages: "queue.Queue" = queue.Queue()
        self.stop = threading.Event()
        self.tab = "main"
        self.main_tab = self.champs_tab = self.runes_tab = None

        root.title(self.ctx.t("app_title"))
        root.configure(bg=T.BG)
        root.geometry("1120x800")
        root.minsize(900, 600)
        self.shell = tk.Frame(root, bg=T.WINDOW, highlightthickness=1, highlightbackground=T.BORDER)
        self.shell.pack(fill="both", expand=True, padx=10, pady=10)
        self.header = tk.Frame(self.shell, bg=T.WINDOW)
        self.header.pack(fill="x", padx=22, pady=(14, 0))
        tk.Frame(self.shell, bg=T.BORDER, height=1).pack(fill="x")
        self.body = tk.Frame(self.shell, bg=T.WINDOW)
        self.body.pack(fill="both", expand=True)
        self.draw_header()
        self.loading()
        self.load_gamedata()

        if start_worker:
            threading.Thread(target=worker, args=(self.acc, self.messages, self.stop), daemon=True).start()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.pump()

    # ---------- başlık ve sekmeler ----------
    def draw_header(self):
        t = self.ctx.t
        for w in self.header.winfo_children():
            w.destroy()
        titles = tk.Frame(self.header, bg=T.WINDOW)
        titles.pack(side="left", pady=(0, 10))
        label(titles, t("app_title"), 18, "bold").pack(anchor="w")
        label(titles, t("app_sub"), 10, fg=T.MUTED).pack(anchor="w")
        langs = tk.Frame(self.header, bg=T.WINDOW)
        langs.pack(side="right", pady=(0, 10), padx=(16, 0))
        for code, name in i18n.LANG_NAMES.items():
            on = self.settings.lang == code
            FlatButton(langs, name, lambda c=code: self.set_lang(c), bg=T.ACCENT if on else T.CHIP,
                       fg=T.WHITE if on else T.MUTED, hover=T.ACCENT_HOVER if on else T.BORDER,
                       font=T.font(9, "bold"), padx=8, pady=3).pack(side="left", padx=2)
        tabs = tk.Frame(self.header, bg=T.WINDOW)
        tabs.pack(side="right", anchor="s")
        for key in ("main", "champs", "runes"):
            on = self.tab == key
            col = tk.Frame(tabs, bg=T.WINDOW)
            col.pack(side="left", padx=2)
            FlatButton(col, t(f"tab_{key}"), lambda k=key: self.show_tab(k), bg=T.WINDOW, fg=T.TEXT if on else T.MUTED,
                       hover=T.PANEL, font=T.font(11, "bold"), padx=14, pady=8).pack()
            tk.Frame(col, bg=T.ACCENT_LINE if on else T.WINDOW, height=2).pack(fill="x")

    def show_tab(self, key):
        self.tab = key
        self.draw_header()
        if not self.main_tab:
            return
        for k, sf in self.scrolls.items():
            sf.pack_forget()
        self.scrolls[key].pack(fill="both", expand=True)
        self.scrolls[key].to_top()
        if key == "champs":
            self.champs_tab.refresh()
        if key == "runes":
            self.runes_tab.build()

    def loading(self, text=None):
        for w in self.body.winfo_children():
            w.destroy()
        self.main_tab = None
        label(self.body, text or self.ctx.t("need_data"), 12, fg=T.MUTED).pack(pady=60)

    def load_gamedata(self):
        lang = self.settings.lang

        def work():
            gd = self.gamedata_factory(lang)
            gd.load()
            return gd

        def done(gd):
            if gd is None:
                self.loading(self.ctx.t("data_failed"))
                self.root.after(15000, self.load_gamedata)
                return
            if lang != self.settings.lang:
                return
            self.ctx.gd = gd
            self.ctx.icons = IconCache(self.root, gd)
            self.acc.name_of = lambda cid: gd.champ_by_id[cid].name if cid in gd.champ_by_id else str(cid)
            self.acc.alias_of = lambda cid: gd.champ_by_id[cid].key.lower() if cid in gd.champ_by_id else None
            self.acc.live_reader = lambda: livegame.read(item_cost=gd.item_cost)
            self.build_tabs()

        self.ctx.run_bg(work, done, error=None)

    def build_tabs(self):
        for w in self.body.winfo_children():
            w.destroy()
        self.scrolls = {k: ScrollFrame(self.body) for k in ("main", "champs", "runes")}
        self.main_tab = MainTab(self.scrolls["main"].inner, self.ctx)
        self.main_tab.frame.pack(fill="both", expand=True)
        self.champs_tab = ChampsTab(self.scrolls["champs"].inner, self.ctx)
        self.champs_tab.frame.pack(fill="both", expand=True)
        self.runes_tab = RunesTab(self.scrolls["runes"].inner, self.ctx)
        self.runes_tab.frame.pack(fill="both", expand=True)
        foot = tk.Frame(self.body, bg=T.WINDOW)
        label(foot, self.ctx.t("disclaimer"), 8, fg=T.DIM, wrap=1050).pack(fill="x", padx=22, pady=(4, 8))
        foot.pack(side="bottom", fill="x")
        self.show_tab(self.tab)

    def set_lang(self, code):
        if code == self.settings.lang:
            return
        self.settings.lang = code
        self.ctx.save()
        self.root.title(self.ctx.t("app_title"))
        self.draw_header()
        self.loading()
        self.load_gamedata()

    # ---------- döngü ----------
    def pump(self):
        last = None
        while not self.messages.empty():
            last = self.messages.get_nowait()
        if last is not None and self.main_tab:
            self.main_tab.update(last)
            if last.phase == "ChampSelect" and last.shown:
                self.runes_tab.follow(last.shown, last.lane, visible=self.tab == "runes")
        self.root.after(200, self.pump)

    def on_close(self):
        self.stop.set()
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
