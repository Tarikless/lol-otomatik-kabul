"""Maç bulununca gecikmeli otomatik kabul. Her tick() bir yoklama yapar ve durum metni döndürür."""
from __future__ import annotations

import math
import time
from typing import Callable

from lcu import Credentials, LcuClient, LcuError, find_credentials

PHASE_TEXT = {
    "None": "İstemci açık",
    "Lobby": "Lobide",
    "Matchmaking": "Sırada, maç aranıyor…",
    "CheckedIntoTournament": "Turnuvaya kayıtlı",
    "ChampSelect": "Şampiyon seçimi",
    "GameStart": "Oyun başlıyor",
    "InProgress": "Oyunda",
    "Reconnect": "Oyuna yeniden bağlan",
    "WaitingForStats": "Maç sonu istatistikleri bekleniyor",
    "PreEndOfGame": "Maç bitti",
    "EndOfGame": "Maç bitti",
}
WAITING = "İstemci bekleniyor…"


class AutoAccepter:
    def __init__(
        self,
        find: Callable[[], Credentials | None] = find_credentials,
        make_client: Callable[[Credentials], LcuClient] = LcuClient,
        delay: float = 2.5,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.find = find
        self.make_client = make_client
        self.delay = delay
        self.clock = clock
        self.enabled = True
        self._client = None
        self._ready_since: float | None = None  # bu ready-check ilk ne zaman görüldü
        self._accept_sent = False

    def tick(self) -> str:
        try:
            return self._tick()
        except LcuError:
            self._client = None
            self._reset()
            return WAITING

    def _reset(self):
        self._ready_since = None
        self._accept_sent = False

    def _tick(self) -> str:
        if self._client is None:
            creds = self.find()
            if creds is None:
                self._reset()
                return WAITING
            self._client = self.make_client(creds)

        status, phase = self._client.request("GET", "/lol-gameflow/v1/gameflow-phase")
        if status != 200 or not isinstance(phase, str):
            return "İstemci yükleniyor…"
        if phase != "ReadyCheck":
            self._reset()
            return PHASE_TEXT.get(phase, f"Durum: {phase}")
        return self._ready_check()

    def _ready_check(self) -> str:
        now = self.clock()
        if self._ready_since is None:
            self._ready_since = now

        status, rc = self._client.request("GET", "/lol-matchmaking/v1/ready-check")
        response = rc.get("playerResponse") if status == 200 and isinstance(rc, dict) else None
        if response == "Accepted":
            return "Maç kabul edildi ✔"
        if response == "Declined":
            return "Maçı reddettin"
        if not self.enabled:
            return "Maç bulundu (otomatik kabul kapalı)"
        if self._accept_sent:
            return "Kabul gönderildi…"

        remaining = self.delay - (now - self._ready_since)
        if remaining > 0:
            return f"Maç bulundu! {math.ceil(remaining)} sn içinde kabul edilecek"

        self._client.request("POST", "/lol-matchmaking/v1/ready-check/accept")
        self._accept_sent = True
        return "Maç kabul edildi ✔"
