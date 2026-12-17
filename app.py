"""LoL Otomatik Kabul — küçük pencere."""
from __future__ import annotations

import queue
import threading
import time
import tkinter as tk

from accepter import AutoAccepter

POLL_SECONDS = 1.0
BG, FG, MUTED = "#0f1923", "#f0e6d2", "#a09b8c"
ON_COLOR, OFF_COLOR = "#0ac8b9", "#5b5a56"


def worker(acc: AutoAccepter, out: "queue.Queue[str]", stop: threading.Event):
    while not stop.is_set():
        try:
            out.put(acc.tick())
        except Exception as e:  # beklenmeyen hata pencereyi öldürmesin
            out.put(f"Hata: {e}")
        stop.wait(POLL_SECONDS)


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.acc = AutoAccepter()
        self.messages: "queue.Queue[str]" = queue.Queue()
        self.stop = threading.Event()
        self.accepted_count = 0
        self._last = ""

        root.title("LoL Otomatik Kabul")
        root.configure(bg=BG, padx=20, pady=16)
        root.resizable(False, False)

        tk.Label(root, text="LoL Otomatik Kabul", bg=BG, fg=FG, font=("Segoe UI", 14, "bold")).pack()
        self.toggle = tk.Button(
            root, width=22, font=("Segoe UI", 11, "bold"), relief="flat", fg="white",
            activeforeground="white", cursor="hand2", command=self.on_toggle,
        )
        self.toggle.pack(pady=(12, 10))
        self.status = tk.Label(root, text="Başlatılıyor…", bg=BG, fg=FG, font=("Segoe UI", 10), width=36)
        self.status.pack()
        self.counter = tk.Label(root, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.counter.pack(pady=(6, 0))
        self.render_toggle()

        threading.Thread(target=worker, args=(self.acc, self.messages, self.stop), daemon=True).start()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.pump()

    def render_toggle(self):
        on = self.acc.enabled
        color = ON_COLOR if on else OFF_COLOR
        self.toggle.configure(
            text="Otomatik kabul: AÇIK" if on else "Otomatik kabul: KAPALI",
            bg=color, activebackground=color,
        )

    def on_toggle(self):
        self.acc.enabled = not self.acc.enabled
        self.render_toggle()

    def pump(self):
        while not self.messages.empty():
            msg = self.messages.get_nowait()
            if msg == "Maç kabul edildi ✔" and self._last != msg:
                self.accepted_count += 1
                self.counter.configure(text=f"Bu oturumda kabul edilen maç: {self.accepted_count}  ·  {time.strftime('%H:%M')}")
            self._last = msg
            self.status.configure(text=msg)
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
