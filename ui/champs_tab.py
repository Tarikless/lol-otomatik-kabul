"""Şampiyonlar sekmesi: 5 koridor x 3 şampiyon, ban listesi, rol atanmazsa koridor."""
from __future__ import annotations

import tkinter as tk

from settings import LANES
from ui import theme as T
from ui.widgets import ChampSearch, FlatButton, card, label


class ChampsTab:
    def __init__(self, parent, ctx):
        self.ctx = ctx
        self.frame = tk.Frame(parent, bg=T.WINDOW, padx=22, pady=18)
        self.rune_buttons: list[tuple[FlatButton, int]] = []
        self.build()

    def build(self):
        ctx, t = self.ctx, self.ctx.t
        for w in self.frame.winfo_children():
            w.destroy()
        self.rune_buttons = []
        label(self.frame, t("champs_note"), 10, fg=T.MUTED, wrap=900).pack(fill="x", pady=(0, 14))
        grid = tk.Frame(self.frame, bg=T.WINDOW)
        grid.pack(fill="x")
        for c in range(3):
            grid.columnconfigure(c, weight=1, uniform="lane")
        for i, lane in enumerate(LANES):
            self._lane_card(grid, lane).master.grid(row=i // 3, column=i % 3, sticky="nsew", padx=6, pady=6)
        self._ban_card(grid).master.grid(row=1, column=2, sticky="nsew", padx=6, pady=6)

        fb = tk.Frame(self.frame, bg=T.WINDOW)
        fb.pack(fill="x", pady=(16, 0))
        label(fb, t("fallback_lane"), 10, fg=T.MUTED).pack(side="left", padx=(6, 10))
        for lane in LANES:
            on = ctx.settings.fallback_lane == lane
            FlatButton(fb, t(f"lane_{lane}"), command=lambda l=lane: self._set_fallback(l),
                       bg=T.ACCENT if on else T.CHIP, fg=T.WHITE if on else T.TEXT,
                       hover=T.ACCENT_HOVER if on else T.BORDER, font=T.font(9, "bold" if on else "normal"),
                       padx=10, pady=5).pack(side="left", padx=3)

    def _set_fallback(self, lane):
        self.ctx.settings.fallback_lane = lane
        self.ctx.save()
        self.build()

    def _badge(self, parent, n, color):
        return tk.Label(parent, text=str(n), font=T.font(9, "bold"), fg="#000000", bg=color, width=2)

    def _lane_card(self, parent, lane):
        ctx, color = self.ctx, T.LANE_COLORS[lane]
        c = card(parent, stripe=color)
        label(c, ctx.t(f"lane_{lane}"), 12, "bold", fg=color).pack(fill="x", pady=(0, 8))
        for i, cid in enumerate(ctx.settings.picks[lane]):
            row = tk.Frame(c, bg=T.PANEL)
            row.pack(fill="x", pady=3)
            self._badge(row, i + 1, color).pack(side="left", padx=(0, 8))
            rb = FlatButton(row, "", bg=T.CHIP, hover=T.BORDER, font=T.font(9), padx=6, pady=4,
                            border=T.BORDER_LIGHT)
            rb.pack(side="right", padx=(8, 0))
            search = ChampSearch(row, ctx.gd.champions, cid, lambda v, l=lane, i=i: self._set_pick(l, i, v),
                                 accent=color, not_found=ctx.t("not_found"), width=12)
            search.pack(side="left", fill="x", expand=True)
            rb.command = lambda s=search, l=lane: ctx.open_runes(s.value, l)
            self.rune_buttons.append((rb, lambda s=search: s.value))
        self.refresh()
        return c

    def _ban_card(self, parent):
        ctx = self.ctx
        c = card(parent, stripe=T.BAN, bg="#170f10")
        label(c, ctx.t("bans"), 12, "bold", fg="#e05a5a").pack(fill="x")
        label(c, ctx.t("bans_note"), 9, fg=T.MUTED, wrap=260).pack(fill="x", pady=(2, 8))
        for i, cid in enumerate(ctx.settings.bans):
            row = tk.Frame(c, bg="#170f10")
            row.pack(fill="x", pady=3)
            self._badge(row, i + 1, T.BAN).pack(side="left", padx=(0, 8))
            ChampSearch(row, ctx.gd.champions, cid, lambda v, i=i: self._set_ban(i, v), accent=T.BAN,
                        not_found=ctx.t("not_found")).pack(side="left", fill="x", expand=True)
        return c

    def _set_pick(self, lane, i, cid):
        self.ctx.settings.picks[lane][i] = cid
        self.ctx.save()
        self.refresh()

    def _set_ban(self, i, cid):
        self.ctx.settings.bans[i] = cid
        self.ctx.save()

    def refresh(self):
        """Rün düğmelerinde ana rün simgesi ve adı."""
        ctx = self.ctx
        for rb, get in self.rune_buttons:
            page = ctx.settings.runes.get(str(get()))
            perk = ctx.gd.perk(page["selectedPerkIds"][0]) if page else None
            if perk:
                img = ctx.icons.get("perk", perk.icon, 22, round_=True, on_ready=self.refresh)
                name = perk.name if len(perk.name) <= 14 else perk.name[:13] + "…"
                rb.configure(text=" " + name, image=img or "", compound="left", fg=T.TEXT)
                rb.image = img
            else:
                rb.configure(text=ctx.t("rune_none"), image="", fg=T.MUTED)
