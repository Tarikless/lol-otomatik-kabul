"""Şampiyon seçimi kararları: oturum JSON'u + ayarlar -> yapılacak eylemler. İstemciyle konuşmaz (test edilebilir).

Kurallar (tasarım dokümanı):
- Seçim: listedeki ilk uygun şampiyon hemen gösterilir (hover); durum değişirse sıradakine geçilir;
  kendi sıran gelince süre bitimine kadar beklenir, kalan <= 2 sn'de kilitlenir.
- Ban: sıra gelince 2 sn beklenir, ban listesindeki ilk uygun şampiyon banlanır.
- Kullanıcı elle başka bir şey gösterir/banlarsa uygulama o eylemde kendi sıralamasına dönmez.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Callable

from settings import LANES, Settings

LOCK_AT_MS = 2000
BAN_DELAY = 2.0
RESEND = 2.0
# Gerçek istemcide ban aşamasında bannable-champion-ids bazen tek elemanlı geliyor; bu kadar küçük listeye güvenilmez.
MIN_BANNABLE = 20  # kilit/ban gönderildi ama istemci hâlâ tamamlanmamış diyorsa bu kadar sn sonra tekrar
PARTNER = {"bottom": "utility", "utility": "bottom", "top": "jungle", "middle": "jungle", "jungle": "middle"}


@dataclass(frozen=True)
class Action:
    kind: str  # hover | lock | ban_hover | ban_lock
    action_id: int
    champion_id: int


def _flat(session: dict) -> list[dict]:
    return [a for group in session.get("actions") or [] for a in group if isinstance(a, dict)]


def _mine(session: dict, kind: str) -> dict | None:
    me = session.get("localPlayerCellId")
    return next((a for a in _flat(session) if a.get("actorCellId") == me and a.get("type") == kind
                 and not a.get("completed")), None)


def _banned(session: dict) -> set[int]:
    b = session.get("bans") or {}
    out = set(b.get("myTeamBans") or []) | set(b.get("theirTeamBans") or [])
    out |= {a.get("championId") for a in _flat(session) if a.get("type") == "ban" and a.get("completed")}
    return {c for c in out if c}


def _ally_claims(session: dict) -> set[int]:
    me = session.get("localPlayerCellId")
    out = set()
    for p in session.get("myTeam") or []:
        if p.get("cellId") != me:
            out |= {p.get("championId") or 0, p.get("championPickIntent") or 0}
    out |= {a.get("championId") or 0 for a in _flat(session)
            if a.get("type") == "pick" and a.get("actorCellId") != me and a.get("isAllyAction")}
    return out - {0}


def _enemy_picks(session: dict) -> set[int]:
    out = {p.get("championId") or 0 for p in session.get("theirTeam") or []}
    out |= {a.get("championId") or 0 for a in _flat(session)
            if a.get("type") == "pick" and not a.get("isAllyAction") and a.get("completed")}
    return out - {0}


def my_lane(session: dict, settings: Settings) -> str:
    me = session.get("localPlayerCellId")
    pos = next((p.get("assignedPosition") for p in session.get("myTeam") or [] if p.get("cellId") == me), "")
    return pos if pos in LANES else settings.fallback_lane


def duo_partner(session: dict, lane: str) -> int | None:
    want = PARTNER.get(lane)
    for p in session.get("myTeam") or []:
        if p.get("cellId") != session.get("localPlayerCellId") and p.get("assignedPosition") == want:
            return p.get("championId") or p.get("championPickIntent") or None
    return None


def enemy_laner(session: dict, lane: str, main_pos: Callable[[int], str | None]) -> int | None:
    """Karşı koridordaki rakip: istemci koridor bildirmiyorsa şampiyonun en çok oynandığı koridordan tahmin."""
    for p in session.get("theirTeam") or []:
        cid = p.get("championId") or 0
        if not cid:
            continue
        pos = p.get("assignedPosition") or main_pos(cid)
        if pos == lane:
            return cid
    return None


def time_left_ms(session: dict, epoch_ms: float) -> float:
    """İstemci kalan süreyi internalNowInEpochMs anındaki anlık görüntü olarak verir; o andan beri geçen süre düşülür."""
    timer = session.get("timer") or {}
    left = timer.get("adjustedTimeLeftInPhase") or 0
    snap = timer.get("internalNowInEpochMs")
    if snap:
        left -= max(0.0, epoch_ms - snap)
    return left


class Planner:
    def __init__(self):
        self.reset()

    def reset(self):
        self._mine_picks: set[int] = set()   # bu seçimde bizim gösterdiklerimiz
        self._mine_bans: set[int] = set()
        self._manual = False
        self._force: int | None = None
        self._ban_seen: dict[int, float] = {}
        self._sent: dict[int, float] = {}     # kilit/ban gönderilen eylem -> son gönderim zamanı
        self._ban_target: dict[int, int] = {}
        self._game = None
        self.status: tuple[str, dict] = ("cs_idle", {})
        self.ban_note = ""
        self.shown_champion: int | None = None

    def manual(self, champion_id: int) -> None:
        """Pencereden 'Göster': bu şampiyonu göster, kendi sıralamana dönme."""
        self._force = champion_id
        self._manual = True
        self._mine_picks.add(champion_id)

    def step(self, session: dict, settings: Settings, pickable: set[int], bannable: set[int], now: float,
             epoch_ms: float | None = None) -> list[Action]:
        """now: süre ölçmek için monoton saat (sn). epoch_ms: duvar saati (ms), istemci zamanlayıcısıyla karşılaştırmak için."""
        self._epoch_ms = time.time() * 1000 if epoch_ms is None else epoch_ms
        game = session.get("gameId")
        if game != self._game:
            force, manual = self._force, self._manual
            self.reset()
            self._game = game
            if force is not None:  # 'Göster' oturum başlamadan basılmışsa koru
                self._force, self._manual = force, manual
                self._mine_picks.add(force)
        acts = self._ban(session, settings, bannable, now)
        acts += self._pick(session, settings, pickable, now)
        return acts

    # --- ban ---
    def _ban(self, session, settings, bannable, now) -> list[Action]:
        a = _mine(session, "ban")
        if not a:
            self.ban_note = "ban eylemi yok"
            return []
        if not a.get("isInProgress") or not settings.toggles.get("ban"):
            self.ban_note = f"ban bekleniyor (sırada={a.get('isInProgress')}, açık={settings.toggles.get('ban')})"
            return []
        if (session.get("timer") or {}).get("phase") == "PLANNING":
            # Gerçek istemcide planlama aşamasında ban eylemi 'sırada' görünür ama ban işlenmez.
            self.ban_note = "planlama aşaması, ban aşaması bekleniyor"
            return []
        cur = a.get("championId") or 0
        if a["id"] in self._sent:  # gönderildi ama istemci hâlâ tamamlanmadı diyor
            target = self._ban_target[a["id"]]
            if now - self._sent[a["id"]] < RESEND:
                return []
            self._sent[a["id"]] = now
            self.ban_note = f"ban tekrar gönderiliyor {target}"
            return ([] if cur == target else [Action("ban_hover", a["id"], target)]) + [Action("ban_lock", a["id"], target)]
        if cur and cur not in self._mine_bans:
            self.ban_note = f"kullanıcı kendisi banlıyor ({cur})"
            return []  # kullanıcı kendisi banlıyor
        taken = _banned(session) | _ally_claims(session)
        use_list = len(bannable) >= MIN_BANNABLE
        cand = next((c for c in settings.bans if c and c not in taken and (not use_list or c in bannable)), None)
        if cand is None:
            self.ban_note = (f"uygun ban yok (liste={settings.bans}, alınmış={sorted(taken)}, "
                             f"banlanabilir={len(bannable)} {sorted(bannable)[:5]})")
            return []
        self.ban_note = f"ban {cand} (banlanabilir listesi {len(bannable)}{'' if use_list else ', kullanılmadı ' + str(sorted(bannable)[:5])})"
        seen = self._ban_seen.setdefault(a["id"], now)
        left = BAN_DELAY - (now - seen)
        if left > 0:
            self.status = ("cs_ban_in", {"champ": cand, "n": math.ceil(left)})
            return []
        self._sent[a["id"]] = now
        self._ban_target[a["id"]] = cand
        self._mine_bans.add(cand)
        self.status = ("cs_banned", {"champ": cand})
        return [Action("ban_hover", a["id"], cand), Action("ban_lock", a["id"], cand)]

    # --- seçim ---
    def _pick(self, session, settings, pickable, now) -> list[Action]:
        a = _mine(session, "pick")
        if not a:
            return []
        cur = a.get("championId") or 0
        self.shown_champion = cur or self.shown_champion
        if not settings.toggles.get("pick") and self._force is None:
            return []
        if cur and cur not in self._mine_picks:
            self._manual = True
            self._force = None
        taken = _banned(session) | _ally_claims(session) | _enemy_picks(session)
        ok = lambda c: c and c not in taken and (not pickable or c in pickable)
        acts: list[Action] = []
        target = cur
        if self._force is not None:
            if cur != self._force:
                acts.append(Action("hover", a["id"], self._force))
            target = self._force
        elif not self._manual:
            lane = my_lane(session, settings)
            cand = next((c for c in settings.picks.get(lane, []) if ok(c)), None)
            if cand is None:
                self.status = ("cs_no_option", {})
                return []
            if cand != cur:
                self._mine_picks.add(cand)
                acts.append(Action("hover", a["id"], cand))
            target = cand
        if target:
            self.shown_champion = target
            self.status = ("cs_manual" if self._manual else "cs_showing", {"champ": target})
        if a.get("isInProgress") and target and settings.toggles.get("pick"):
            left = time_left_ms(session, self._epoch_ms)
            if left <= LOCK_AT_MS and ok(target):
                self.status = ("cs_locked", {"champ": target})
                if a["id"] in self._sent and now - self._sent[a["id"]] < RESEND:
                    return acts
                self._sent[a["id"]] = now
                return acts + [Action("lock", a["id"], target)]
            if not self._manual:
                self.status = ("cs_waiting_lock", {"champ": target, "n": math.ceil(left / 1000)})
        return acts
