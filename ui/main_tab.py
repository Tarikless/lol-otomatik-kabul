"""Ana ekran: otomatik işlem düğmeleri, Sıçra tuşu, durum; şampiyon seçiminde Build / Eşleşme / Uyum panelleri."""
from __future__ import annotations

import tkinter as tk

from opgg import LANE_TO_OPGG, OPGG_TO_LANE
from settings import TOGGLES
from ui import theme as T
from ui.widgets import FlatButton, card, label


class MainTab:
    def __init__(self, parent, ctx):
        self.ctx = ctx
        self.frame = tk.Frame(parent, bg=T.WINDOW, padx=22, pady=18)
        self.snap = None
        self.build_data = None      # (champ, lane) -> Build | "error"
        self.build_key = None
        self.enemy = None           # (champ id, lane)
        self.counters = None
        self.counter_key = None
        self.syn = None
        self.syn_key = None
        self._their_seen = None
        self._live_missing = None
        self.game_labels = None
        self._main_pos: dict[int, str | None] = {}
        self.build()

    # ---------- iskelet ----------
    def build(self):
        ctx, t = self.ctx, self.ctx.t
        for w in self.frame.winfo_children():
            w.destroy()
        self.frame.columnconfigure(0, weight=2, uniform="m")
        self.frame.columnconfigure(1, weight=3, uniform="m")
        left = tk.Frame(self.frame, bg=T.WINDOW)
        left.grid(row=0, column=0, sticky="new", padx=(0, 16))
        label(left, t("auto_actions"), 11, "bold", fg=T.MUTED).pack(fill="x", pady=(0, 8))
        for k in TOGGLES:
            on = ctx.settings.toggles[k]
            bg, fg = (T.ACCENT, T.WHITE) if on else (T.CHIP, T.MUTED)
            row = tk.Frame(left, bg=bg, cursor="hand2", highlightthickness=1,
                           highlightbackground=T.ACCENT_LINE if on else T.BORDER)
            row.pack(fill="x", pady=4)
            a = label(row, t("tg_" + k), 11, "bold", fg=fg, bg=bg, padx=14, pady=10)
            a.pack(side="left", fill="x", expand=True)
            b = label(row, t("on") if on else t("off"), 10, "bold", fg=fg, bg=bg, padx=14, pady=10)
            b.pack(side="right")
            for w in (row, a, b):
                w.bind("<Button-1>", lambda e, k=k: self._toggle(k))
        fk = tk.Frame(left, bg=T.WINDOW)
        fk.pack(fill="x", pady=(10, 4))
        label(fk, t("flash_key"), 10, fg="#c9c2b2").pack(side="left")
        for key in ("F", "D"):
            on = ctx.settings.flash_key == key
            FlatButton(fk, key, lambda key=key: self._flash(key), bg=T.ACCENT if on else T.CHIP,
                       fg=T.WHITE if on else T.TEXT, hover=T.ACCENT_HOVER if on else T.BORDER,
                       font=T.font(11, "bold"), padx=14, pady=4).pack(side="right", padx=3)
        ow = tk.Frame(left, bg=T.WINDOW)
        ow.pack(fill="x", pady=(6, 0))
        on = ctx.settings.overwrite_runes
        label(ow, t("overwrite_runes"), 9, fg="#c9c2b2", wrap=250).pack(side="left", fill="x", expand=True)
        FlatButton(ow, t("on") if on else t("off"), self._overwrite, bg=T.ACCENT if on else T.CHIP,
                   fg=T.WHITE if on else T.MUTED, hover=T.ACCENT_HOVER if on else T.BORDER,
                   font=T.font(9, "bold"), padx=10, pady=4).pack(side="right")
        label(left, t("pick_note"), 9, fg=T.MUTED, wrap=330).pack(fill="x", pady=(8, 0))
        self.build_box = tk.Frame(left, bg=T.WINDOW)
        self.build_box.pack(fill="x", pady=(14, 0))

        right = tk.Frame(self.frame, bg=T.WINDOW)
        right.grid(row=0, column=1, sticky="new")
        st = card(right, stripe=T.ACCENT_LINE)
        st.master.pack(fill="x")
        label(st, t("status"), 10, "bold", fg=T.MUTED).pack(fill="x")
        self.status = label(st, "…", 14, "bold", wrap=520)
        self.status.pack(fill="x", pady=(4, 0))
        self.match_box = tk.Frame(right, bg=T.WINDOW)
        self.match_box.pack(fill="x", pady=(14, 0))
        self.render_panels()

    def _toggle(self, k):
        self.ctx.settings.toggles[k] = not self.ctx.settings.toggles[k]
        self.ctx.save()
        self.build()

    def _overwrite(self):
        self.ctx.settings.overwrite_runes = not self.ctx.settings.overwrite_runes
        self.ctx.save()
        self.build()

    def _flash(self, key):
        self.ctx.settings.flash_key = key
        self.ctx.save()
        self.build()

    # ---------- canlı veri ----------
    def update(self, snap):
        self.snap = snap
        if self.status.winfo_exists():
            self.status.configure(text=snap.status or "…")
        if snap.phase in ("GameStart", "InProgress"):
            self._in_game(snap)
            return
        if snap.phase != "ChampSelect":
            if self.build_key or self.enemy or self.syn_key:
                self.build_key = self.enemy = self.syn_key = self.counter_key = None
                self.build_data = self.counters = self.syn = None
                self._their_seen = None
                self.render_panels()
            return
        ctx = self.ctx
        lane = snap.lane or "middle"
        if snap.shown and (snap.shown, lane) != self.build_key:
            self.build_key = (snap.shown, lane)
            self.build_data = None
            ch = ctx.gd.champ_by_id.get(snap.shown)
            if ch:
                key = self.build_key
                ctx.run_bg(lambda: ctx.opgg.build(ch.key.lower(), LANE_TO_OPGG[lane]),
                           lambda r: self._got("build", key, r), error="error")
            self.render_panels()
        their = tuple(snap.their)
        if their != self._their_seen:
            self._their_seen = their
            self._resolve_enemy(list(their), lane)
        partner_key = (snap.partner, lane) if snap.partner else None
        if partner_key != self.syn_key:
            self.syn_key, self.syn = partner_key, None
            pch = ctx.gd.champ_by_id.get(snap.partner) if snap.partner else None
            if pch:
                ctx.run_bg(lambda: ctx.opgg.synergies(pch.key.lower(), LANE_TO_OPGG[lane]),
                           lambda r: self._got("syn", partner_key, r), error="error")
            self.render_panels()

    # ---------- oyun sırası ----------
    def _in_game(self, snap):
        ctx = self.ctx
        live = snap.live
        if live and live.my_alias:
            ch = ctx.gd.champ_by_alias.get(live.my_alias)
            lane = live.my_position or (self.build_key[1] if self.build_key else ctx.settings.fallback_lane)
            if ch and (ch.id, lane) != self.build_key:
                self.build_key, self.build_data = (ch.id, lane), None
                key = self.build_key
                ctx.run_bg(lambda: ctx.opgg.build(ch.key.lower(), LANE_TO_OPGG[lane]),
                           lambda r: self._got("build", key, r), error="error")
                self._owned_seen = None
                self.render_panels()
                return
        owned = tuple(sorted(live.my_items)) if live else None
        if not getattr(self, "game_labels", None) or not self.game_labels["time"].winfo_exists() \
                or owned != getattr(self, "_owned_seen", None) or (live is None) != self._live_missing:
            self._owned_seen = owned
            self.render_panels()
        self._fill_game(live)

    def _fmt_gold(self, n: int) -> str:
        s = f"{abs(n) / 1000:.1f}k"
        return s.replace(".", ",") if self.ctx.settings.lang == "tr" else s

    def _fill_game(self, live):
        t, g = self.ctx.t, getattr(self, "game_labels", None)
        if not g or not g["time"].winfo_exists():
            return
        if live is None:
            g["time"].configure(text="--:--")
            return
        g["time"].configure(text=f"{live.seconds // 60:02d}:{live.seconds % 60:02d}")
        g["score"].configure(text=f"{live.my_kills_team}  –  {live.enemy_kills_team}")
        d = live.gold_diff
        if abs(d) < 100:
            g["gold"].configure(text=t("gold_even"), fg=T.TEXT)
        elif d > 0:
            g["gold"].configure(text=t("gold_ahead", n=self._fmt_gold(d)), fg=T.GOOD)
        else:
            g["gold"].configure(text=t("gold_behind", n=self._fmt_gold(d)), fg="#e05a5a")
        g["gold_sides"].configure(text=f"{t('your_team')} {self._fmt_gold(live.my_gold)}  ·  {t('enemy_team')} {self._fmt_gold(live.enemy_gold)}")

    def _game_panel(self):
        t = self.ctx.t
        live = self.snap.live
        self._live_missing = live is None
        c = card(self.match_box, stripe=T.ACCENT_LINE, bg=T.PANEL_DARK)
        c.master.pack(fill="x")
        label(c, t("in_game"), 13, "bold").pack(fill="x")
        if live is None:
            label(c, t("live_waiting"), 10, fg=T.MUTED).pack(fill="x", pady=(6, 0))
        row = tk.Frame(c, bg=T.PANEL_DARK)
        row.pack(fill="x", pady=(8, 0))
        g = {}
        for key, title in (("time", t("game_time")), ("score", t("score"))):
            box = tk.Frame(row, bg=T.PANEL_DARK)
            box.pack(side="left", padx=(0, 40))
            label(box, title, 9, "bold", fg=T.MUTED).pack(anchor="w")
            g[key] = label(box, "", 22, "bold")
            g[key].pack(anchor="w")
        label(c, t("gold_title"), 9, "bold", fg=T.MUTED).pack(fill="x", pady=(12, 0))
        g["gold"] = label(c, "", 16, "bold")
        g["gold"].pack(fill="x")
        g["gold_sides"] = label(c, "", 10, fg="#c9c2b2")
        g["gold_sides"].pack(fill="x")
        label(c, t("gold_note"), 8, fg=T.DIM, wrap=500).pack(fill="x", pady=(6, 0))
        self.game_labels = g
        self._fill_game(live)

    def _resolve_enemy(self, their, lane):
        ctx = self.ctx

        def work():
            for cid in their:
                if cid not in self._main_pos:
                    ch = ctx.gd.champ_by_id.get(cid)
                    try:
                        self._main_pos[cid] = OPGG_TO_LANE.get(ctx.opgg.main_position(ch.key.lower())) if ch else None
                    except Exception:
                        self._main_pos[cid] = None
                if self._main_pos.get(cid) == lane:
                    return cid
            return None

        def done(cid):
            if cid and (cid, lane) != self.enemy:
                self.enemy, self.counters = (cid, lane), None
                key = self.enemy
                ch = ctx.gd.champ_by_id[cid]
                ctx.run_bg(lambda: ctx.opgg.counters(ch.key.lower(), LANE_TO_OPGG[lane]),
                           lambda r: self._got("counters", key, r), error="error")
                self.render_panels()

        ctx.run_bg(work, done)

    def _got(self, what, key, result):
        if what == "build" and key == self.build_key:
            self.build_data = result
        elif what == "counters" and key == self.enemy:
            self.counters = result
        elif what == "syn" and key == self.syn_key:
            self.syn = result
        else:
            return
        self.render_panels()

    # ---------- paneller ----------
    def render_panels(self):
        for box in (self.build_box, self.match_box):
            if box.winfo_exists():
                for w in box.winfo_children():
                    w.destroy()
        if self.snap and self.snap.phase in ("GameStart", "InProgress"):
            self._game_panel()
            self._build_panel(self.match_box)
            return
        if not self.snap or self.snap.phase != "ChampSelect":
            label(self.match_box, self.ctx.t("cs_panels_hint"), 10, fg=T.MUTED, wrap=520).pack(fill="x")
            return
        self._build_panel()
        self._matchup_panel()
        if self.syn_key:
            self._synergy_panel()
        label(self.match_box, self.ctx.t("only_suggestion"), 9, fg=T.MUTED, wrap=520).pack(fill="x", pady=(10, 0))

    def _portrait(self, parent, cid, size, ring=None, bg=T.PANEL_DARK):
        ch = self.ctx.gd.champ_by_id.get(cid)
        img = self.ctx.icons.get("champion", ch.icon, size, on_ready=self.render_panels) if ch else None
        lb = tk.Label(parent, image=img or "", bg=bg, width=size, height=size,
                      highlightthickness=2 if ring else 0, highlightbackground=ring or bg)
        lb.image = img
        return lb

    def _item(self, parent, iid, size, bg=T.PANEL_DARK, border=T.BORDER_LIGHT):
        it = self.ctx.gd.item(iid)
        img = self.ctx.icons.get("item", it.icon, size, on_ready=self.render_panels) if it else None
        lb = tk.Label(parent, image=img or "", bg=bg, width=size, height=size, highlightthickness=1,
                      highlightbackground=border)
        lb.image = img
        return lb, (it.name if it else str(iid))

    def _build_panel(self, parent=None):
        ctx, t = self.ctx, self.ctx.t
        if not self.build_key:
            return
        cid = self.build_key[0]
        ch = ctx.gd.champ_by_id.get(cid)
        live = self.snap.live if self.snap else None
        owned = set(live.my_items) if live else set()
        c = card(parent or self.build_box, stripe=T.ACCENT, bg=T.PANEL_DARK)
        c.master.pack(fill="x", pady=(12, 0) if parent else 0)
        head = tk.Frame(c, bg=T.PANEL_DARK)
        head.pack(fill="x")
        self._portrait(head, cid, 44).pack(side="left", padx=(0, 10))
        hl = tk.Frame(head, bg=T.PANEL_DARK)
        hl.pack(side="left", fill="x")
        label(hl, t("build_title", champ=ch.name if ch else "?"), 12, "bold").pack(fill="x")
        b = self.build_data
        if b is None:
            label(hl, t("loading"), 9, fg=T.MUTED).pack(fill="x")
            return
        if b == "error":
            label(hl, t("fetch_failed"), 9, fg="#e05a5a", wrap=260).pack(fill="x")
            return
        label(hl, f"{t('build_sub')} · {ctx.pct(b.win_rate)} · {ctx.games(b.play)}", 9, fg=T.GOOD).pack(fill="x")
        if b.spells:
            sp = tk.Frame(c, bg=T.PANEL_DARK)
            sp.pack(fill="x", pady=(8, 0))
            order = list(b.spells)
            if 4 in order:
                other = order[1] if order[0] == 4 else order[0]
                order = [4, other] if ctx.settings.flash_key == "D" else [other, 4]
            names = []
            for sid in order:
                s = ctx.gd.spell(sid)
                img = ctx.icons.get("spell", s.icon, 30, on_ready=self.render_panels) if s else None
                lb = tk.Label(sp, image=img or "", bg=T.PANEL_DARK, width=30, height=30)
                lb.image = img
                lb.pack(side="left", padx=(0, 4))
                names.append(s.name if s else str(sid))
            label(sp, f"{names[0]} (D) + {names[1]} (F)", 9, fg="#c9c2b2").pack(side="left", padx=6)
        for title, ids, numbered in ((t("starter"), b.starter, False), (t("core"), b.core + ([b.boots] if b.boots else []), True)):
            label(c, title, 9, "bold", fg=T.MUTED).pack(fill="x", pady=(10, 2))
            for n, iid in enumerate(ids):
                row = tk.Frame(c, bg=T.PANEL_DARK)
                row.pack(fill="x", pady=1)
                if numbered:
                    label(row, str(n + 1) if n < len(b.core) else "+", 9, "bold", fg=T.MUTED, width=2).pack(side="left")
                have = iid in owned
                lb, name = self._item(row, iid, 30, border=T.GOOD if have else (T.ACCENT_LINE if numbered and n < len(b.core) else T.BORDER_LIGHT))
                lb.pack(side="left", padx=(0, 8))
                label(row, name + (f"  {t('owned')}" if have else ""), 10, "bold" if numbered else "normal",
                      fg=T.GOOD if have else T.TEXT).pack(side="left")
        if b.late:
            label(c, t("late"), 9, "bold", fg=T.MUTED).pack(fill="x", pady=(10, 2))
            row = tk.Frame(c, bg=T.PANEL_DARK)
            row.pack(fill="x")
            names = []
            for iid in b.late:
                lb, name = self._item(row, iid, 30)
                lb.pack(side="left", padx=(0, 6))
                names.append(name)
            label(c, " · ".join(names), 9, fg="#c9c2b2", wrap=320).pack(fill="x", pady=(4, 0))
        if b.skills:
            sk = tk.Frame(c, bg=T.PANEL_DARK)
            sk.pack(fill="x", pady=(10, 0))
            label(sk, t("skills"), 9, "bold", fg=T.MUTED).pack(side="left", padx=(0, 8))
            for i, k in enumerate(b.skills):
                tk.Label(sk, text=k, font=T.font(10, "bold"), fg="#f07a86" if i == 0 else T.TEXT, bg=T.CHIP, width=3,
                         highlightthickness=1, highlightbackground=T.BORDER_LIGHT).pack(side="left")
                if i < len(b.skills) - 1:
                    label(sk, " › ", 10, fg=T.MUTED).pack(side="left")

    def _list(self, parent, rows, lane):
        ctx, t = self.ctx, self.ctx.t
        mine = set(ctx.settings.picks.get(lane, []))
        for m in rows:
            ch = ctx.gd.champ_by_alias.get(m.alias)
            if not ch:
                continue
            r = tk.Frame(parent, bg=T.PANEL_DARK)
            r.pack(fill="x", pady=2)
            self._portrait(r, ch.id, 34).pack(side="left", padx=(0, 10))
            label(r, ch.name, 11, "bold").pack(side="left")
            if ch.id in mine:
                tk.Label(r, text=t("in_list"), font=T.font(8, "bold"), fg="#f07a86", bg="#2a1215", padx=6,
                         highlightthickness=1, highlightbackground="#5a2028").pack(side="left", padx=8)
            showing = self.snap and self.snap.shown == ch.id
            FlatButton(r, t("showing") if showing else t("show"), lambda c=ch.id: self._show(c),
                       bg=T.ACCENT if showing else T.CHIP, fg=T.WHITE if showing else T.TEXT,
                       hover=T.ACCENT_HOVER if showing else T.BORDER, font=T.font(9, "bold"), padx=10, pady=4,
                       width=12).pack(side="right")
            st = tk.Frame(r, bg=T.PANEL_DARK)
            st.pack(side="right", padx=10)
            label(st, ctx.pct(m.my_win_rate), 11, "bold", fg=T.GOOD if m.my_win_rate >= 53 else T.TEXT,
                  anchor="e").pack(fill="x")
            label(st, ctx.games(m.play), 8, fg=T.MUTED, anchor="e").pack(fill="x")

    def _show(self, cid):
        self.ctx.acc.manual_pick(cid)

    def _matchup_panel(self):
        ctx, t = self.ctx, self.ctx.t
        lane = self.snap.lane or "middle"
        c = card(self.match_box, stripe=T.LANE_COLORS.get(lane, T.ACCENT_LINE), bg=T.PANEL_DARK)
        c.master.pack(fill="x")
        label(c, t("matchup"), 13, "bold").pack(fill="x", pady=(0, 6))
        if not self.enemy or self.enemy[1] != lane:
            label(c, t("enemy_waiting"), 10, fg=T.MUTED, wrap=500).pack(fill="x")
            return
        cid = self.enemy[0]
        ch = ctx.gd.champ_by_id.get(cid)
        head = tk.Frame(c, bg=T.PANEL_DARK)
        head.pack(fill="x")
        self._portrait(head, cid, 44, ring=T.BAN).pack(side="left", padx=(0, 10))
        hl = tk.Frame(head, bg=T.PANEL_DARK)
        hl.pack(side="left")
        label(hl, t("your_enemy", champ=ch.name if ch else "?"), 12, "bold").pack(fill="x")
        label(hl, t("guessed_lane", lane=t(f"lane_{lane}")), 9, fg=T.MUTED).pack(fill="x")
        label(c, t("best_against", champ=ch.name if ch else "?"), 10, "bold", fg=T.MUTED).pack(fill="x", pady=(10, 4))
        if self.counters is None:
            label(c, t("loading"), 10, fg=T.MUTED).pack(fill="x")
        elif self.counters == "error":
            label(c, t("fetch_failed"), 10, fg="#e05a5a").pack(fill="x")
        elif not self.counters:
            label(c, t("no_data"), 10, fg=T.MUTED).pack(fill="x")
        else:
            self._list(c, self.counters, lane)

    def _synergy_panel(self):
        ctx, t = self.ctx, self.ctx.t
        lane = self.snap.lane or "middle"
        pid = self.syn_key[0]
        ch = ctx.gd.champ_by_id.get(pid)
        c = card(self.match_box, stripe="#4fc3d9", bg=T.PANEL_DARK)
        c.master.pack(fill="x", pady=(12, 0))
        head = tk.Frame(c, bg=T.PANEL_DARK)
        head.pack(fill="x")
        self._portrait(head, pid, 44, ring="#4fc3d9").pack(side="left", padx=(0, 10))
        hl = tk.Frame(head, bg=T.PANEL_DARK)
        hl.pack(side="left")
        label(hl, t("teammate", champ=ch.name if ch else "?"), 12, "bold").pack(fill="x")
        label(hl, t("synergy_sub", lane=t(f"lane_{lane}")), 9, fg=T.MUTED).pack(fill="x")
        box = tk.Frame(c, bg=T.PANEL_DARK)
        box.pack(fill="x", pady=(8, 0))
        if self.syn is None:
            label(box, t("loading"), 10, fg=T.MUTED).pack(fill="x")
        elif self.syn == "error":
            label(box, t("fetch_failed"), 10, fg="#e05a5a").pack(fill="x")
        else:
            self._list(box, self.syn, lane)
