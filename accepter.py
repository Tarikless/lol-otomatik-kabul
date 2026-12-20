"""Ana döngü: her tick() istemciyi bir kez yoklar; maç bulununca gecikmeli kabul eder, şampiyon seçiminde
champselect.Planner'ın kararlarını uygular, gösterilen şampiyon değişince rün ve büyüleri yükler.
tick() ayarlardaki dilde durum metni döndürür; ayrıntılar self.snapshot'ta.
"""
from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

import i18n
from champselect import Planner, duo_partner, my_lane
from lcu import Credentials, LcuClient, LcuError, find_credentials
from livegame import LiveGameError
from opgg import LANE_TO_OPGG, OpggError
from runes import apply_runes, apply_spells
from settings import Settings

PHASES = {"None", "Lobby", "Matchmaking", "CheckedIntoTournament", "ChampSelect", "GameStart", "InProgress",
          "Reconnect", "WaitingForStats", "PreEndOfGame", "EndOfGame"}
CS = "/lol-champ-select/v1/session"


def execute(client, action, log: Callable[[str], None] = lambda line: None) -> int:
    """Bir Planner eylemini istemciye gönderir; durum kodunu döndürür.

    Kilit/ban tek istekte yapılır (şampiyon + completed: true): ayrı 'göster' ve 'tamamla' istekleri art arda
    gidince istemci tamamlamayı göstermeden önce işleyebiliyor ve kilit atılmıyordu. Olmazsa /complete denenir.
    """
    path = f"{CS}/actions/{action.action_id}"
    if action.kind in ("hover", "ban_hover"):
        status, _ = client.request("PATCH", path, {"championId": action.champion_id})
    else:
        status, _ = client.request("PATCH", path, {"championId": action.champion_id, "completed": True})
        if not 200 <= status < 300:
            log(f"{action.kind} {action.champion_id} PATCH -> {status}, /complete deneniyor")
            status, _ = client.request("POST", f"{path}/complete")
    log(f"{action.kind} action={action.action_id} champ={action.champion_id} -> {status}")
    return status


def _thread(fn: Callable[[], None]) -> None:
    threading.Thread(target=fn, daemon=True).start()


@dataclass
class Snapshot:
    status: str = ""
    phase: str | None = None
    lane: str | None = None           # benim koridorum (istemci adı)
    shown: int | None = None          # gösterilen/kilitlenen şampiyonum
    their: list = field(default_factory=list)  # rakiplerin seçtiği şampiyonlar
    partner: int | None = None        # ikili ortağımın şampiyonu
    live: object | None = None        # oyun sırasında livegame.LiveGame


class AutoAccepter:
    def __init__(
        self,
        find: Callable[[], Credentials | None] = find_credentials,
        make_client: Callable[[Credentials], LcuClient] = LcuClient,
        delay: float = 2.5,
        clock: Callable[[], float] = time.monotonic,
        settings: Settings | None = None,
        opgg=None,
        run_async: Callable[[Callable[[], None]], None] = _thread,
        live_reader: Callable[[], object] | None = None,
    ):
        self.find = find
        self.make_client = make_client
        self.delay = delay
        self.clock = clock
        self.settings = settings or Settings()
        self.opgg = opgg
        self.run_async = run_async
        self.live_reader = live_reader  # oyun sırasında canlı veri (pencere bağlar)
        self.log: Callable[[str], None] = lambda line: None  # pencere bir dosyaya bağlar
        self.alias_of: Callable[[int], str | None] = lambda cid: None  # şampiyon id -> op.gg/Riot alias
        self.name_of: Callable[[int], str] = lambda cid: str(cid)
        self.snapshot = Snapshot()
        self.planner = Planner()
        self._client = None
        self._ready_since: float | None = None
        self._accept_sent = False
        self._applied: int | None = None  # rün/büyü uygulanan şampiyon
        self._applied_page: dict | None = None  # istemciye en son yazılan rün sayfası
        self._rune_note = ""

    # eski arayüz: pencere düğmesi
    @property
    def enabled(self) -> bool:
        return self.settings.toggles["accept"]

    @enabled.setter
    def enabled(self, v: bool) -> None:
        self.settings.toggles["accept"] = v

    def t(self, key: str, **kw) -> str:
        return i18n.t(key, self.settings.lang, **kw)

    def manual_pick(self, champion_id: int) -> None:
        self.planner.manual(champion_id)

    def tick(self) -> str:
        try:
            text = self._tick()
        except LcuError:
            self._client = None
            self._reset()
            self.snapshot = Snapshot(phase=None)
            text = self.t("st_waiting")
        self.snapshot.status = text
        return text

    def _reset(self):
        self._ready_since = None
        self._accept_sent = False

    def _leave_champ_select(self):
        self.planner.reset()
        self._applied = None
        self._applied_page = None
        self._rune_note = ""

    def _tick(self) -> str:
        if self._client is None:
            creds = self.find()
            if creds is None:
                self._reset()
                self.snapshot = Snapshot()
                return self.t("st_waiting")
            self._client = self.make_client(creds)

        status, phase = self._client.request("GET", "/lol-gameflow/v1/gameflow-phase")
        if status != 200 or not isinstance(phase, str):
            return self.t("st_loading")
        if phase != "ChampSelect":
            self._leave_champ_select()
            self.snapshot = Snapshot(phase=phase)
        if phase == "ReadyCheck":
            return self._ready_check()
        self._reset()
        if phase == "ChampSelect":
            return self._champ_select()
        if phase == "InProgress" and self.live_reader:
            try:
                self.snapshot.live = self.live_reader()
            except LiveGameError:
                self.snapshot.live = None
        return self.t(f"ph_{phase}") if phase in PHASES else self.t("ph_other", phase=phase)

    # ---- kabul ----
    def _ready_check(self) -> str:
        now = self.clock()
        if self._ready_since is None:
            self._ready_since = now
        status, rc = self._client.request("GET", "/lol-matchmaking/v1/ready-check")
        response = rc.get("playerResponse") if status == 200 and isinstance(rc, dict) else None
        if response == "Accepted":
            return self.t("st_accepted")
        if response == "Declined":
            return self.t("st_declined")
        if not self.enabled:
            return self.t("st_found_off")
        if self._accept_sent:
            return self.t("st_accept_sent")
        remaining = self.delay - (now - self._ready_since)
        if remaining > 0:
            return self.t("st_found_in", n=math.ceil(remaining))
        self._client.request("POST", "/lol-matchmaking/v1/ready-check/accept")
        self._accept_sent = True
        return self.t("st_accepted")

    # ---- şampiyon seçimi ----
    def _ids(self, path: str) -> set[int]:
        status, data = self._client.request("GET", path)
        return set(data) if status == 200 and isinstance(data, list) else set()

    def _champ_select(self) -> str:
        status, session = self._client.request("GET", CS)
        if status != 200 or not isinstance(session, dict):
            return self.t("ph_ChampSelect")
        pickable = self._ids("/lol-champ-select/v1/pickable-champion-ids")
        bannable = self._ids("/lol-champ-select/v1/bannable-champion-ids")
        for a in self.planner.step(session, self.settings, pickable, bannable, self.clock()):
            execute(self._client, a, self.log)
        lane = my_lane(session, self.settings)
        shown = self.planner.shown_champion
        self.snapshot = Snapshot(
            phase="ChampSelect", lane=lane, shown=shown,
            their=[p.get("championId") for p in session.get("theirTeam") or [] if p.get("championId")],
            partner=duo_partner(session, lane),
        )
        if shown and shown != self._applied:
            self._applied = shown
            self._apply_loadout(shown, lane)
        elif shown and self.settings.toggles.get("runes"):
            # Seçim sırasında Rünler sekmesinde başka bir sayfa seçildi/düzenlendi: hemen yeniden yaz.
            page = self.settings.runes.get(str(shown))
            if page and page != self._applied_page:
                self._set_runes(shown, page, "kayıtlı, değişti")
        key, kw = self.planner.status
        if self.planner.ban_note != getattr(self, "_ban_logged", None):
            self._ban_logged = self.planner.ban_note
            self.log(f"ban: {self.planner.ban_note}")
        if (key, kw.get("champ")) != getattr(self, "_logged", None):
            self._logged = (key, kw.get("champ"))
            mine = [a for g in session.get("actions") or [] for a in g if a.get("actorCellId") == session.get("localPlayerCellId")]
            self.log(f"durum {key} {kw} lane={lane} timer={session.get('timer')} benim={[(a.get('type'), a.get('championId'), a.get('isInProgress'), a.get('completed')) for a in mine]}")
        kw = {k: (self.name_of(v) if k == "champ" else v) for k, v in kw.items()}
        text = self.t(key, **kw) if key != "cs_idle" else self.t("ph_ChampSelect")
        return f"{text} · {self._rune_note}" if self._rune_note else text

    def _apply_loadout(self, champ: int, lane: str) -> None:
        """Gösterilen şampiyon değişince: rünler (kayıtlı sayfa, yoksa op.gg'nin 1. sayfası) ve büyüler (op.gg build)."""
        self._rune_note = ""
        page = self.settings.runes.get(str(champ))
        runes_on = self.settings.toggles.get("runes")
        if runes_on and page:
            self._set_runes(champ, page, "kayıtlı")
        alias = self.alias_of(champ)
        want_opgg_runes = runes_on and not page and self.opgg and alias
        want_spells = self.settings.toggles.get("spells") and self.opgg and alias
        if runes_on and not page and not want_opgg_runes:
            self.log(f"runes champ={champ} -> kayıtlı sayfa yok, op.gg kullanılamıyor")
        if not (want_opgg_runes or want_spells):
            return
        pos = LANE_TO_OPGG.get(lane, "mid")
        client, flash = self._client, self.settings.flash_key

        def job():
            if want_opgg_runes:
                try:
                    pages = self.opgg.rune_pages(alias, pos)
                    if pages and self._applied == champ:
                        p = pages[0]
                        self._set_runes(champ, {"primaryStyleId": p.primary, "subStyleId": p.sub,
                                                "selectedPerkIds": list(p.perks)}, "op.gg", client)
                except (OpggError, LcuError) as e:
                    self.log(f"runes champ={champ} op.gg -> {e}")
            if want_spells:
                try:
                    build = self.opgg.build(alias, pos)
                    if self._applied == champ and build.spells:
                        apply_spells(client, build.spells, flash)
                        self.log(f"spells champ={champ} -> {build.spells}")
                except (OpggError, LcuError) as e:
                    self.log(f"spells champ={champ} -> {e}")

        self.run_async(job)

    def _set_runes(self, champ: int, page: dict, source: str, client=None) -> None:
        self._applied_page = {k: (list(v) if isinstance(v, list) else v) for k, v in page.items()}
        result = apply_runes(client or self._client, page, self.name_of(champ), self.settings.overwrite_runes, self.log)
        self.log(f"runes champ={champ} ({source}) -> {result}")
        self._rune_note = self.t(result)
