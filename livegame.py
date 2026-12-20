"""Oyun sırasında durum: Riot'un Live Client Data API'si (oyun açıkken https://127.0.0.1:2999).

Bu API yalnızca kendi cebindeki altını verir; rakiplerin harcanmamış altını görünmez. Bu yüzden takım
altını, oyuncuların üzerindeki eşyaların toplam değeriyle tahmin edilir (fark "tahmini" olarak gösterilir).
"""
from __future__ import annotations

import json
import ssl
import urllib.request
from dataclasses import dataclass, field
from typing import Callable

LIVE_URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"
_POS = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "UTILITY": "utility"}
_PREFIX = "game_character_displayname_"


class LiveGameError(Exception):
    """Oyun verisi okunamadı (oyun henüz yüklenmedi ya da açık değil)."""


def _http_json(url: str):
    # Oyunun kendi sertifikası; bağlantı sadece bu bilgisayarın içinde.
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(url, timeout=1.5, context=ctx) as r:
        return json.loads(r.read())


@dataclass
class LiveGame:
    seconds: int
    my_alias: str | None          # Riot alias küçük harf, ör. "monkeyking"
    my_position: str | None       # istemci koridor adı (top, jungle, middle, bottom, utility)
    my_team: str | None           # ORDER | CHAOS
    my_items: list = field(default_factory=list)
    my_gold: int = 0              # takımın eşya değeri
    enemy_gold: int = 0
    my_kills_team: int = 0
    enemy_kills_team: int = 0

    @property
    def gold_diff(self) -> int:
        return self.my_gold - self.enemy_gold


def parse(data: dict, item_cost: Callable[[int], int | None]) -> LiveGame:
    me_id = (data.get("activePlayer") or {}).get("riotId") or (data.get("activePlayer") or {}).get("summonerName")
    players = data.get("allPlayers") or []
    me = next((p for p in players if me_id and me_id in (p.get("riotId"), p.get("summonerName"))), None)
    team = me.get("team") if me else None
    gold = {"ORDER": 0, "CHAOS": 0}
    kills = {"ORDER": 0, "CHAOS": 0}
    for p in players:
        t = p.get("team")
        if t not in gold:
            continue
        kills[t] += int((p.get("scores") or {}).get("kills") or 0)
        for it in p.get("items") or []:
            gold[t] += int(item_cost(it.get("itemID")) or 0) * int(it.get("count") or 1)
    enemy = "CHAOS" if team == "ORDER" else "ORDER"
    alias = None
    my_items = []
    if me:
        raw = me.get("rawChampionName") or ""
        alias = (raw[len(_PREFIX):] if raw.startswith(_PREFIX) else me.get("championName") or "").replace(" ", "").lower() or None
        for it in me.get("items") or []:
            my_items += [it.get("itemID")] * int(it.get("count") or 1)
    return LiveGame(
        seconds=int((data.get("gameData") or {}).get("gameTime") or 0),
        my_alias=alias,
        my_position=_POS.get((me or {}).get("position") or ""),
        my_team=team,
        my_items=my_items,
        my_gold=gold.get(team, 0) if team else 0,
        enemy_gold=gold[enemy] if team else 0,
        my_kills_team=kills.get(team, 0) if team else 0,
        enemy_kills_team=kills[enemy] if team else 0,
    )


def read(fetch_json=_http_json, item_cost: Callable[[int], int | None] = lambda i: None) -> LiveGame:
    try:
        data = fetch_json(LIVE_URL)
    except (OSError, ValueError) as e:
        raise LiveGameError(str(e)) from e
    if not isinstance(data, dict) or "allPlayers" not in data:
        raise LiveGameError("oyun verisi henüz hazır değil")
    return parse(data, item_cost)
