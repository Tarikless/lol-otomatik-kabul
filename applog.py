"""Tanı günlüğü: şampiyon seçiminde istemciye gönderilen eylemler ve yanıtları. Sorun bildirirken bu dosya gönderilir."""
from __future__ import annotations

import time
from pathlib import Path

MAX_BYTES = 512_000


class FileLog:
    def __init__(self, path: Path, clock=lambda: time.strftime("%Y-%m-%d %H:%M:%S")):
        self.path = Path(path)
        self.clock = clock
        try:
            if self.path.is_file() and self.path.stat().st_size > MAX_BYTES:
                self.path.unlink()
        except OSError:
            pass

    def __call__(self, line: str) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(f"{self.clock()} {line}\n")
        except OSError:
            pass
