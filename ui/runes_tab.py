"""Rünler sekmesi: op.gg önerileri (en çok oynanan 3 sayfa) ve simgeli rün düzenleyici."""
from __future__ import annotations

import tkinter as tk

from gamedata import SHARD_ROWS
from opgg import LANE_TO_OPGG
from settings import LANES
from ui import theme as T
from ui.widgets import ChampSearch, FlatButton, card, label


def page_to_model(gd, page: dict | None) -> dict:
    """Rün sayfası -> düzenleyici durumu {pt, ks, p[3], st, s{satır:sütun}, sh[3]} (sütun indeksleri)."""
    m = {"pt": 8000, "ks": 0, "p": [0, 0, 0], "st": 8400, "s": {0: 0, 1: 0}, "sh": [0, 0, 0]}
    if not page:
        return m
    perks = page["selectedPerkIds"]
    pst, sst = gd.style(page["primaryStyleId"]), gd.style(page["subStyleId"])
    if not pst or not sst:
        return m
    m["pt"], m["st"] = pst.id, sst.id
    m["ks"] = next((i for i, k in enumerate(pst.keystones) if k.id == perks[0]), 0)
    for r, row in enumerate(pst.rows[:3]):
        m["p"][r] = next((i for i, k in enumerate(row) if k.id in perks[1:4]), 0)
    s = {}
    for r, row in enumerate(sst.rows[:3]):
        for i, k in enumerate(row):
            if k.id in perks[4:6]:
                s[r] = i
    m["s"] = s if len(s) == 2 else {0: 0, 1: 0}
    for r in range(3):
        row = SHARD_ROWS[r]
        m["sh"][r] = row.index(perks[6 + r]) if perks[6 + r] in row else 0
    return m


def model_to_page(gd, m: dict) -> dict:
    pst, sst = gd.style(m["pt"]), gd.style(m["st"])
    perks = [pst.keystones[m["ks"]].id] + [pst.rows[r][m["p"][r]].id for r in range(3)]
    perks += [sst.rows[r][m["s"][r]].id for r in sorted(m["s"])]
    perks += [SHARD_ROWS[r][m["sh"][r]] for r in range(3)]
    return {"primaryStyleId": pst.id, "subStyleId": sst.id, "selectedPerkIds": perks}


class RunesTab:
    def __init__(self, parent, ctx):
        self.ctx = ctx
        self.frame = tk.Frame(parent, bg=T.WINDOW, padx=22, pady=18)
        self.cid: int | None = None
        self.lane = "middle"
        self.sugg = None          # None | "loading" | "error" | [RunePage]
        self.sugg_for = None
        self.chosen = None
        self._followed = None     # en son takip edilen (şampiyon, koridor)

    # --- dış çağrılar ---
    def champions(self) -> list[int]:
        out = []
        for lane in LANES:
            for c in self.ctx.settings.picks[lane]:
                if c not in out:
                    out.append(c)
        return out

    def open(self, cid: int, lane: str | None = None):
        self.cid = cid
        self.lane = lane or self._lane_of(cid)
        self.build()

    def follow(self, cid: int, lane: str | None, visible: bool) -> None:
        """Şampiyon seçiminde gösterilen şampiyon DEĞİŞİNCE sekme onu seçer (öneriler kendiliğinden gelir).
        Aynı şampiyon için tekrar çağrılınca dokunmaz: kullanıcı sekmede başka şampiyona bakabilsin."""
        if (cid, lane) == self._followed:
            return
        self._followed = (cid, lane)
        self.cid, self.lane = cid, lane or self._lane_of(cid)
        if visible:
            self.build()

    def _lane_of(self, cid) -> str:
        return next((l for l in LANES if cid in self.ctx.settings.picks[l]), self.lane)

    # --- çizim ---
    def build(self):
        ctx, t = self.ctx, self.ctx.t
        for w in self.frame.winfo_children():
            w.destroy()
        champs = self.champions()
        if self.cid is None or (self.cid not in champs and self.cid not in ctx.gd.champ_by_id):
            self.cid = champs[0]
        top = tk.Frame(self.frame, bg=T.WINDOW)
        top.pack(fill="x")
        label(top, t("champion"), 10, "bold", fg=T.MUTED).pack(side="left")
        search = ChampSearch(top, ctx.gd.champions, 0, lambda c: self.open(c), not_found=t("not_found"), width=22)
        search.pack(side="right")
        search.var.set("")
        label(top, t("search_any"), 9, fg=T.MUTED).pack(side="right", padx=(0, 8))
        chips = tk.Frame(self.frame, bg=T.WINDOW)
        chips.pack(fill="x", pady=(6, 14))
        for i, c in enumerate(champs + ([self.cid] if self.cid not in champs else [])):
            on = c == self.cid
            ch = ctx.gd.champ_by_id.get(c)
            img = ctx.icons.get("champion", ch.icon, 22, on_ready=self.build) if ch else None
            b = FlatButton(chips, " " + (ch.name if ch else str(c)), lambda c=c: self.open(c), image=img or "",
                           bg=T.ACCENT if on else T.CHIP, fg=T.WHITE if on else T.TEXT,
                           hover=T.ACCENT_HOVER if on else T.BORDER, font=T.font(9, "bold" if on else "normal"),
                           padx=6, pady=3)
            b.image = img
            b.grid(row=i // 8, column=i % 8, sticky="w", padx=3, pady=3)
        self._suggestions()
        self._editor()
        if self.sugg_for != (self.cid, self.lane):
            self.frame.after(50, self._fetch)  # öneriler butona basmadan gelsin
        label(self.frame, t("disclaimer"), 8, fg=T.DIM, wrap=900).pack(fill="x", pady=(14, 0))

    def _suggestions(self):
        ctx, t = self.ctx, self.ctx.t
        c = card(self.frame, bg=T.PANEL)
        c.master.pack(fill="x", pady=(0, 14))
        name = ctx.gd.champ_by_id[self.cid].name if self.cid in ctx.gd.champ_by_id else "?"
        head = tk.Frame(c, bg=T.PANEL)
        head.pack(fill="x")
        txt = tk.Frame(head, bg=T.PANEL)
        txt.pack(side="left", fill="x", expand=True)
        label(txt, t("opgg_title", champ=name), 13, "bold").pack(fill="x")
        label(txt, t("opgg_note"), 9, fg=T.MUTED).pack(fill="x")
        loaded = isinstance(self.sugg, list) and self.sugg_for == (self.cid, self.lane)
        FlatButton(head, t("refresh") if loaded else t("fetch_suggestions"), self._fetch, bg=T.ACCENT, fg=T.WHITE,
                   hover=T.ACCENT_HOVER, font=T.font(10, "bold"), padx=14, pady=8).pack(side="right")
        lanes = tk.Frame(c, bg=T.PANEL)
        lanes.pack(fill="x", pady=(8, 0))
        label(lanes, t("rune_lane"), 9, fg=T.MUTED).pack(side="left", padx=(0, 8))
        for lane in LANES:
            on = lane == self.lane
            FlatButton(lanes, t(f"lane_{lane}"), lambda l=lane: self._set_lane(l), bg=T.CHIP, fg=T.TEXT if on else T.DIM,
                       hover=T.BORDER, font=T.font(9, "bold" if on else "normal"), padx=8, pady=3,
                       border=T.LANE_COLORS[lane] if on else None).pack(side="left", padx=2)
        if self.sugg_for != (self.cid, self.lane):
            return
        if self.sugg == "loading":
            label(c, t("loading"), 10, fg=T.MUTED).pack(fill="x", pady=(10, 0))
            return
        if self.sugg == "error":
            label(c, t("fetch_failed"), 10, fg="#e05a5a").pack(fill="x", pady=(10, 0))
            return
        row = tk.Frame(c, bg=T.PANEL)
        row.pack(fill="x", pady=(10, 0))
        for i in range(3):
            row.columnconfigure(i, weight=1, uniform="s")
        for i, pg in enumerate(self.sugg):
            self._sugg_card(row, i, pg).master.grid(row=0, column=i, sticky="nsew", padx=4)

    def _sugg_card(self, parent, i, pg):
        ctx, t, gd = self.ctx, self.ctx.t, self.ctx.gd
        on = self.chosen == (self.cid, i)
        c = card(parent, bg=T.PANEL_DARK, padx=10, pady=10)
        c.master.configure(bg=T.ACCENT_LINE if on else T.BORDER)
        ks, sst = gd.perk(pg.perks[0]), gd.style(pg.sub)
        pst = gd.style(pg.primary)
        top = tk.Frame(c, bg=T.PANEL_DARK)
        top.pack(fill="x")
        img = ctx.icons.get("perk", ks.icon, 40, round_=True, on_ready=self.build) if ks else None
        il = tk.Label(top, image=img or "", bg=T.PANEL_DARK, highlightthickness=2,
                      highlightbackground=T.TREE_COLORS.get(pg.primary, T.BORDER))
        il.image = img
        il.pack(side="left", padx=(0, 8))
        mid = tk.Frame(top, bg=T.PANEL_DARK)
        mid.pack(side="left", fill="x", expand=True)
        label(mid, f"{i + 1}. {ks.name if ks else '?'}", 11, "bold").pack(fill="x")
        label(mid, f"{pst.name if pst else ''} / {sst.name if sst else ''}", 9, fg=T.MUTED).pack(fill="x")
        names = [gd.perk(p).name for p in pg.perks[1:6] if gd.perk(p)]
        label(c, " · ".join(names), 9, fg="#c9c2b2", wrap=230).pack(fill="x", pady=(6, 4))
        stats = tk.Frame(c, bg=T.PANEL_DARK)
        stats.pack(fill="x")
        label(stats, ctx.games(pg.play), 9, fg=T.MUTED).pack(side="left")
        label(stats, f"{t('win_rate')} {ctx.pct(pg.win_rate)}", 10, "bold",
              fg=T.GOOD if pg.win_rate >= 52 else T.TEXT).pack(side="right")
        FlatButton(c, t("chosen") if on else t("choose_this"), lambda: self._choose(i, pg),
                   bg=T.ACCENT if on else T.CHIP, fg=T.WHITE if on else T.TEXT, hover=T.ACCENT_HOVER if on else T.BORDER,
                   font=T.font(9, "bold"), anchor="center").pack(fill="x", pady=(8, 0))
        return c

    def _set_lane(self, lane):
        self.lane = lane
        self.build()

    def _fetch(self):
        ctx = self.ctx
        ch = ctx.gd.champ_by_id.get(self.cid)
        if not ch:
            return
        key = (self.cid, self.lane)
        self.sugg, self.sugg_for = "loading", key
        self.build()

        def done(result):
            if self.sugg_for == key:
                self.sugg = result
                self.build()

        ctx.run_bg(lambda: ctx.opgg.rune_pages(ch.key.lower(), LANE_TO_OPGG[self.lane]), done, error="error")

    def _choose(self, i, pg):
        self.chosen = (self.cid, i)
        self.ctx.settings.runes[str(self.cid)] = {"primaryStyleId": pg.primary, "subStyleId": pg.sub,
                                                   "selectedPerkIds": list(pg.perks)}
        self.ctx.save()
        self.build()

    # --- düzenleyici ---
    def _model(self):
        return page_to_model(self.ctx.gd, self.ctx.settings.runes.get(str(self.cid)))

    def _commit(self, m):
        self.ctx.settings.runes[str(self.cid)] = model_to_page(self.ctx.gd, m)
        self.chosen = None
        self.ctx.save()
        self.build()

    def _opt(self, parent, perk_icon, name, on, size, color, cmd, bg, kind="perk", wrap=110):
        f = tk.Frame(parent, bg="#171717" if on else bg, cursor="hand2", padx=4, pady=6)
        img = self.ctx.icons.get(kind, perk_icon, size, gray=not on, round_=True, on_ready=self.build)
        il = tk.Label(f, image=img or "", bg=f.cget("bg"), highlightthickness=2 if on else 0,
                      highlightbackground=color, width=size, height=size)
        il.image = img
        il.pack()
        nl = tk.Label(f, text=name, font=T.font(9, "bold" if on else "normal"), fg=T.TEXT if on else T.DIM,
                      bg=f.cget("bg"), wraplength=wrap, justify="center")
        nl.pack(pady=(4, 0))
        for w in (f, il, nl):
            w.bind("<Button-1>", lambda e: cmd())
        return f

    def _grid(self, parent, items, cols, bg):
        g = tk.Frame(parent, bg=bg)
        g.pack(fill="x", pady=2)
        for i in range(cols):
            g.columnconfigure(i, weight=1, uniform="o")
        for i, make in enumerate(items):
            make(g).grid(row=0, column=i, sticky="nsew", padx=2)
        return g

    def _editor(self):
        ctx, t, gd = self.ctx, self.ctx.t, self.ctx.gd
        m = self._model()
        pst, sst = gd.style(m["pt"]), gd.style(m["st"])
        if not pst or not sst:
            return
        pc, sc = T.TREE_COLORS.get(pst.id, T.ACCENT_LINE), T.TREE_COLORS.get(sst.id, T.ACCENT_LINE)
        wrap = tk.Frame(self.frame, bg=T.WINDOW)
        wrap.pack(fill="x")
        wrap.columnconfigure(0, weight=3)
        wrap.columnconfigure(1, weight=2)
        name = gd.champ_by_id[self.cid].name if self.cid in gd.champ_by_id else "?"

        # ana ağaç
        left = card(wrap, stripe=pc, bg=T.PANEL_DARK)
        left.master.grid(row=0, column=0, sticky="new", padx=(0, 8))
        head = tk.Frame(left, bg=T.PANEL_DARK)
        head.pack(fill="x", pady=(0, 10))
        img = ctx.icons.get("perk", pst.icon, 48, on_ready=self.build)
        il = tk.Label(head, image=img or "", bg=T.PANEL_DARK)
        il.image = img
        il.pack(side="left", padx=(0, 10))
        hl = tk.Frame(head, bg=T.PANEL_DARK)
        hl.pack(side="left")
        label(hl, name, 15, "bold").pack(fill="x")
        label(hl, t("primary_tree", tree=pst.name), 10, "bold", fg=pc).pack(fill="x")
        if str(self.cid) in ctx.settings.runes:
            FlatButton(head, t("clear_runes"), self._clear, bg=T.CHIP, fg=T.MUTED, hover=T.BORDER, font=T.font(9),
                       padx=8, pady=3).pack(side="right")
        else:
            label(head, t("rune_none"), 9, fg=T.MUTED).pack(side="right")

        trees = tk.Frame(left, bg=T.PANEL_DARK)
        trees.pack(fill="x", pady=(0, 8))
        for st in gd.styles:
            on = st.id == pst.id
            timg = ctx.icons.get("perk", st.icon, 26, gray=not on, on_ready=self.build)
            b = FlatButton(trees, " " + st.name, lambda s=st: self._set_primary(m, s.id), image=timg or "",
                           bg=T.CHIP if on else T.PANEL, fg=T.TEXT if on else T.DIM, hover=T.BORDER,
                           font=T.font(9, "bold" if on else "normal"), padx=6, pady=3,
                           border=T.TREE_COLORS.get(st.id) if on else T.BORDER)
            b.image = timg
            b.pack(side="left", padx=2)
        label(left, t("keystone"), 9, "bold", fg=T.MUTED).pack(fill="x", pady=(4, 2))
        self._grid(left, [lambda g, i=i, k=k: self._opt(g, k.icon, k.name, i == m["ks"], 56, pc,
                                                        lambda i=i: self._set(m, "ks", i), T.PANEL_DARK)
                          for i, k in enumerate(pst.keystones)], max(3, len(pst.keystones)), T.PANEL_DARK)
        tk.Frame(left, bg=T.BORDER, height=1).pack(fill="x", pady=6)
        for r, row in enumerate(pst.rows[:3]):
            self._grid(left, [lambda g, i=i, k=k, r=r: self._opt(g, k.icon, k.name, m["p"][r] == i, 40, pc,
                                                                 lambda i=i, r=r: self._set_row(m, "p", r, i), T.PANEL_DARK)
                              for i, k in enumerate(row)], 3, T.PANEL_DARK)

        # ikincil ağaç + parçalar
        right = tk.Frame(wrap, bg=T.WINDOW)
        right.grid(row=0, column=1, sticky="new")
        sec = card(right, stripe=sc, bg=T.PANEL_DARK)
        sec.master.pack(fill="x")
        sh = tk.Frame(sec, bg=T.PANEL_DARK)
        sh.pack(fill="x", pady=(0, 6))
        simg = ctx.icons.get("perk", sst.icon, 36, on_ready=self.build)
        sl = tk.Label(sh, image=simg or "", bg=T.PANEL_DARK)
        sl.image = simg
        sl.pack(side="left", padx=(0, 8))
        label(sh, t("secondary_tree"), 12, "bold").pack(anchor="w")
        label(sh, sst.name, 10, "bold", fg=sc).pack(anchor="w")
        tr = tk.Frame(sec, bg=T.PANEL_DARK)
        tr.pack(fill="x", pady=(0, 6))
        for st in gd.styles:
            if st.id == pst.id:
                continue
            on = st.id == sst.id
            timg = ctx.icons.get("perk", st.icon, 26, gray=not on, on_ready=self.build)
            b = FlatButton(tr, "", lambda s=st: self._set_secondary(m, s.id), image=timg or "", bg=T.CHIP if on else T.PANEL,
                           hover=T.BORDER, padx=4, pady=3, border=T.TREE_COLORS.get(st.id) if on else T.BORDER)
            b.image = timg
            b.pack(side="left", padx=2)
        label(sec, t("pick_two"), 9, fg=T.MUTED).pack(fill="x")
        for r, row in enumerate(sst.rows[:3]):
            self._grid(sec, [lambda g, i=i, k=k, r=r: self._opt(g, k.icon, k.name, m["s"].get(r) == i, 32, sc,
                                                                lambda i=i, r=r: self._set_sec(m, r, i), T.PANEL_DARK, wrap=90)
                             for i, k in enumerate(row)], 3, T.PANEL_DARK)
        shc = card(right, bg=T.PANEL_DARK)
        shc.master.pack(fill="x", pady=(10, 0))
        label(shc, t("shards"), 12, "bold").pack(fill="x", pady=(0, 4))
        for r, row in enumerate(SHARD_ROWS):
            self._grid(shc, [lambda g, i=i, sid=sid, r=r: self._opt(g, gd.shard_icon(sid), gd.shard_name(sid), m["sh"][r] == i, 26,
                                                                    T.SHARD_COLOR, lambda i=i, r=r: self._set_row(m, "sh", r, i),
                                                                    T.PANEL_DARK, wrap=90)
                             for i, sid in enumerate(row)], 3, T.PANEL_DARK)

    # --- düzenleme işlemleri ---
    def _set(self, m, k, v):
        m[k] = v
        self._commit(m)

    def _set_row(self, m, k, r, i):
        m[k][r] = i
        self._commit(m)

    def _set_primary(self, m, sid):
        if sid == m["pt"]:
            return
        if sid == m["st"]:
            m["st"] = next(s.id for s in self.ctx.gd.styles if s.id != sid)
            m["s"] = {0: 0, 1: 0}
        m.update(pt=sid, ks=0, p=[0, 0, 0])
        self._commit(m)

    def _set_secondary(self, m, sid):
        m.update(st=sid, s={0: 0, 1: 0})
        self._commit(m)

    def _set_sec(self, m, r, i):
        s = dict(m["s"])
        s[r] = i
        if len(s) > 2:
            del s[next(k for k in s if k != r)]
        m["s"] = s
        self._commit(m)

    def _clear(self):
        self.ctx.settings.runes.pop(str(self.cid), None)
        self.ctx.save()
        self.build()
