"""Ortak bileşenler: düz düğme, kaydırılabilir alan, renk şeritli kart, yazarak şampiyon arama kutusu."""
from __future__ import annotations

import tkinter as tk
from typing import Callable

from ui import theme as T


class FlatButton(tk.Label):
    """Her platformda aynı görünen, klavyeyle de basılabilen düz düğme."""

    def __init__(self, parent, text="", command=None, bg=T.CHIP, fg=T.TEXT, hover=None, font=None,
                 padx=12, pady=6, image=None, compound="left", border=None, **kw):
        super().__init__(parent, text=text, bg=bg, fg=fg, font=font or T.font(10), padx=padx, pady=pady,
                         image=image, compound=compound, cursor="hand2", takefocus=1,
                         highlightthickness=1 if border else 0, highlightbackground=border or bg,
                         highlightcolor=border or T.ACCENT_LINE, **kw)
        self.command = command
        self._bg, self._hover = bg, hover
        self.bind("<Button-1>", lambda e: self.invoke())
        self.bind("<Return>", lambda e: self.invoke())
        self.bind("<space>", lambda e: self.invoke())
        self.bind("<Enter>", lambda e: hover and self.configure(bg=hover))
        self.bind("<Leave>", lambda e: self.configure(bg=self._bg))

    def invoke(self):
        if self.command:
            self.command()

    def set_colors(self, bg, fg=None, hover=None, border=None):
        self._bg, self._hover = bg, hover
        self.configure(bg=bg, fg=fg or self.cget("fg"))
        if border is not None:
            self.configure(highlightthickness=1 if border else 0, highlightbackground=border or bg)


class ScrollFrame(tk.Frame):
    """Dikey kaydırılabilir alan; içerik self.inner'a eklenir."""

    def __init__(self, parent, bg=T.WINDOW):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        bar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview, bg=T.PANEL, troughcolor=T.WINDOW,
                           activebackground=T.BORDER_LIGHT, bd=0, highlightthickness=0, width=10)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.bind_all("<MouseWheel>", self._wheel, add="+")
        self.bind_all("<Button-4>", lambda e: self._scroll(e, -1), add="+")
        self.bind_all("<Button-5>", lambda e: self._scroll(e, 1), add="+")

    def _inside(self, e) -> bool:
        if not self.winfo_ismapped():
            return False
        x, y = self.winfo_pointerxy()
        w = self.winfo_containing(x, y)
        while w is not None:
            if w is self:
                return True
            w = w.master
        return False

    def _wheel(self, e):
        if self._inside(e):
            self.canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")

    def _scroll(self, e, d):
        if self._inside(e):
            self.canvas.yview_scroll(d, "units")

    def to_top(self):
        self.canvas.yview_moveto(0)


def card(parent, stripe: str | None = None, bg=T.PANEL, padx=14, pady=12) -> tk.Frame:
    """Kenarlıklı panel; üstte isteğe bağlı 3 px renk şeridi. İçerik çerçevesini döndürür (outer=.master)."""
    outer = tk.Frame(parent, bg=T.BORDER, padx=1, pady=1)
    if stripe:
        tk.Frame(outer, bg=stripe, height=3).pack(fill="x")
    inner = tk.Frame(outer, bg=bg, padx=padx, pady=pady)
    inner.pack(fill="both", expand=True)
    return inner


def label(parent, text="", size=10, weight="normal", fg=T.TEXT, bg=None, wrap=0, **kw) -> tk.Label:
    kw.setdefault("anchor", "w")
    kw.setdefault("justify", "left")
    return tk.Label(parent, text=text, font=T.font(size, weight), fg=fg, bg=bg or parent.cget("bg"),
                    wraplength=wrap, **kw)


class _EntryText:
    """StringVar yerine: silinen değişkenler başka iş parçacığında çöpe gidince Tk uyarı veriyordu."""

    def __init__(self, entry: tk.Entry):
        self.entry = entry

    def get(self) -> str:
        return self.entry.get()

    def set(self, text: str) -> None:
        self.entry.delete(0, "end")
        self.entry.insert(0, text)


class ChampSearch(tk.Frame):
    """Yazarak şampiyon arama: tıklayınca boşalır, yazdıkça eşleşen ilk 6 şampiyon altta listelenir.
    Enter ilk sonucu seçer, Esc kapatır; seçim yapılmazsa eski değer geri gelir."""

    MAX = 6

    def __init__(self, parent, champions: list, value: int, on_change: Callable[[int], None],
                 accent=T.ACCENT_LINE, not_found="—", width=16):
        super().__init__(parent, bg=parent.cget("bg"))
        self.champions = champions  # [Champ]
        self.by_id = {c.id: c for c in champions}
        self.value = value
        self.on_change = on_change
        self.accent = accent
        self.not_found = not_found
        self.entry = tk.Entry(self, bg=T.CHIP, fg=T.TEXT, insertbackground=T.TEXT,
                              relief="flat", font=T.font(11), width=width, highlightthickness=1,
                              highlightbackground=T.BORDER_LIGHT, highlightcolor=accent)
        self.entry.pack(fill="x", ipady=5)
        self.var = _EntryText(self.entry)
        self.var.set(self._champ_name(value))
        self.popup: tk.Toplevel | None = None
        self.matches: list = []
        self.entry.bind("<FocusIn>", self._focus)
        self.entry.bind("<KeyRelease>", self._typed)
        self.entry.bind("<Return>", lambda e: self._choose(0))
        self.entry.bind("<Escape>", lambda e: self._escape())
        self.entry.bind("<Down>", lambda e: self._move(1))
        self.entry.bind("<Up>", lambda e: self._move(-1))
        self.entry.bind("<FocusOut>", lambda e: self.after(150, self._cancel))
        self._hi = 0

    def _champ_name(self, cid) -> str:
        c = self.by_id.get(cid)
        return c.name if c else ""

    def set_value(self, cid: int):
        self.value = cid
        self.var.set(self._champ_name(cid))

    def _focus(self, e):
        self.var.set("")
        self._show("")

    def _typed(self, e):
        if e.keysym in ("Return", "Escape", "Up", "Down", "Tab"):
            return
        self._show(self.var.get())

    def _filter(self, q: str) -> list:
        q = q.strip().casefold()
        hits = [c for c in self.champions if q in c.name.casefold()]
        hits.sort(key=lambda c: (not c.name.casefold().startswith(q), c.name.casefold()))
        return hits[: self.MAX]

    def _show(self, q: str):
        self.matches = self._filter(q)
        self._hi = 0
        if self.popup is None:
            self.popup = tk.Toplevel(self)
            self.popup.overrideredirect(True)
            self.popup.configure(bg=T.BORDER_LIGHT)
            self.popup.attributes("-topmost", True)
        for w in self.popup.winfo_children():
            w.destroy()
        box = tk.Frame(self.popup, bg="#111111", padx=4, pady=4)
        box.pack(fill="both", expand=True, padx=1, pady=1)
        self._rows = []
        if not self.matches:
            label(box, self.not_found, 10, fg=T.MUTED, bg="#111111").pack(fill="x", padx=8, pady=6)
        for i, c in enumerate(self.matches):
            r = tk.Label(box, text=c.name, font=T.font(11), fg=T.TEXT, bg="#111111", anchor="w", padx=10, pady=5,
                         cursor="hand2")
            r.pack(fill="x")
            r.bind("<ButtonPress-1>", lambda e, i=i: self._choose(i))
            r.bind("<Enter>", lambda e, i=i: self._highlight(i))
            self._rows.append(r)
        self._highlight(0 if q else -1)
        self.update_idletasks()
        x, y = self.entry.winfo_rootx(), self.entry.winfo_rooty() + self.entry.winfo_height() + 2
        self.popup.geometry(f"{max(self.entry.winfo_width(), 180)}x{box.winfo_reqheight() + 2}+{x}+{y}")
        self.popup.deiconify()

    def _highlight(self, i):
        self._hi = i
        for j, r in enumerate(self._rows):
            r.configure(bg="#262626" if j == i else "#111111")

    def _move(self, d):
        if self.matches:
            self._highlight(max(0, min(len(self.matches) - 1, self._hi + d)))

    def _choose(self, i):
        if i < 0:
            i = 0
        if 0 <= self._hi < len(self.matches) and i == 0:
            i = self._hi
        if i < len(self.matches):
            c = self.matches[i]
            self.value = c.id
            self.var.set(c.name)
            self._hide()
            self.winfo_toplevel().focus_set()
            self.on_change(c.id)
        return "break"

    def _escape(self):
        self.var.set(self._champ_name(self.value))
        self._hide()
        self.winfo_toplevel().focus_set()
        return "break"

    def _cancel(self):
        if self.popup is not None and self.focus_get() is not self.entry:
            self.var.set(self._champ_name(self.value))
            self._hide()

    def _hide(self):
        if self.popup is not None:
            self.popup.destroy()
            self.popup = None
