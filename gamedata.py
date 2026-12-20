"""Oyun verisi (şampiyon, rün, büyü, eşya) Riot'un herkese açık Data Dragon CDN'inden; diske önbelleğe alınır.

İstemci kapalıyken de ayar yapılabilsin diye istemci yerine buradan okunur. Kimlikler istemcininkilerle aynıdır.
"""
from __future__ import annotations

import json
import ssl
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

CDN = "https://ddragon.leagueoflegends.com"
LOCALES = {"tr": "tr_TR", "en": "en_US"}
STYLE_ORDER = [8000, 8100, 8200, 8400, 8300]
FILES = ["champion.json", "runesReforged.json", "summoner.json", "item.json"]

# İstatistik parçaları Data Dragon'da yok: satırlar ve simgeler sabit.
SHARD_ROWS = [[5008, 5005, 5007], [5008, 5010, 5001], [5011, 5013, 5001]]
SHARDS = {
    5008: ("StatModsAdaptiveForceIcon.png", "Uyarlanır Kuvvet", "Adaptive Force"),
    5005: ("StatModsAttackSpeedIcon.png", "Saldırı Hızı", "Attack Speed"),
    5007: ("StatModsCDRScalingIcon.png", "Yetenek Hızı", "Ability Haste"),
    5010: ("StatModsMovementSpeedIcon.png", "Hareket Hızı", "Move Speed"),
    5001: ("StatModsHealthScalingIcon.png", "Artan Can", "Health Scaling"),
    5011: ("StatModsHealthPlusIcon.png", "Can", "Health"),
    5013: ("StatModsTenacityIcon.png", "Direnç ve Yavaşlatma Direnci", "Tenacity and Slow Resist"),
}


class GameDataError(Exception):
    """Ne ağdan ne önbellekten veri alınabildi."""


def _http(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "lol-otomatik-kabul"})
    with urllib.request.urlopen(req, timeout=15, context=ssl.create_default_context()) as r:
        return r.read()


def http_json(url: str):
    return json.loads(_http(url))


@dataclass(frozen=True)
class Champ:
    id: int
    key: str  # Riot alias, ör. "MonkeyKing"
    name: str
    icon: str


@dataclass(frozen=True)
class Perk:
    id: int
    name: str
    icon: str


@dataclass(frozen=True)
class Style:
    id: int
    name: str
    icon: str
    keystones: list = field(hash=False)
    rows: list = field(hash=False)


@dataclass(frozen=True)
class Spell:
    id: int
    key: str
    name: str
    icon: str


@dataclass(frozen=True)
class Item:
    id: int
    name: str
    icon: str
    gold: int = 0  # toplam değeri


class GameData:
    def __init__(self, cache_dir: Path, lang: str = "tr", fetch_json=http_json, fetch_bytes=_http):
        self.cache = Path(cache_dir)
        self.lang = lang if lang in LOCALES else "tr"
        self.fetch_json = fetch_json
        self.fetch_bytes = fetch_bytes
        self.version: str | None = None
        self.champions: list[Champ] = []
        self.champ_by_id: dict[int, Champ] = {}
        self.champ_by_alias: dict[str, Champ] = {}
        self.styles: list[Style] = []
        self._perks: dict[int, Perk] = {}
        self._spells: dict[int, Spell] = {}
        self._items: dict[int, Item] = {}

    # --- yükleme ---
    def _dir(self, version: str) -> Path:
        return self.cache / "ddragon" / version / LOCALES[self.lang]

    def _cached_version(self) -> str | None:
        root = self.cache / "ddragon"
        ok = [d.name for d in root.iterdir() if (d / LOCALES[self.lang] / FILES[-1]).exists()] if root.exists() else []
        return max(ok, key=lambda v: [int(x) if x.isdigit() else 0 for x in v.split(".")]) if ok else None

    def load(self) -> None:
        raw = None
        try:
            version = self.fetch_json(f"{CDN}/api/versions.json")[0]
            d = self._dir(version)
            if not all((d / f).exists() for f in FILES):
                raw = {f: self.fetch_json(f"{CDN}/cdn/{version}/data/{LOCALES[self.lang]}/{f}") for f in FILES}
                d.mkdir(parents=True, exist_ok=True)
                for f, v in raw.items():
                    (d / f).write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError, KeyError, IndexError):
            version = self._cached_version()
            if version is None:
                raise GameDataError("Data Dragon'a ulaşılamadı ve önbellek yok")
        if raw is None:
            d = self._dir(version)
            try:
                raw = {f: json.loads((d / f).read_text(encoding="utf-8")) for f in FILES}
            except (OSError, ValueError) as e:
                raise GameDataError(str(e)) from e
        self.version = version
        self._parse(raw)

    def _parse(self, raw: dict) -> None:
        champs = [Champ(int(v["key"]), v["id"], v["name"], v["image"]["full"]) for v in raw["champion.json"]["data"].values()]
        self.champions = sorted(champs, key=lambda c: c.name.casefold())
        self.champ_by_id = {c.id: c for c in champs}
        self.champ_by_alias = {c.key.lower(): c for c in champs}
        by_id = {s["id"]: s for s in raw["runesReforged.json"]}
        self.styles, self._perks = [], {}
        for sid in [i for i in STYLE_ORDER if i in by_id] + [i for i in by_id if i not in STYLE_ORDER]:
            s = by_id[sid]
            slots = [[Perk(r["id"], r["name"], r["icon"]) for r in slot["runes"]] for slot in s["slots"]]
            for row in slots:
                for p in row:
                    self._perks[p.id] = p
            self.styles.append(Style(sid, s["name"], s["icon"], slots[0], slots[1:]))
        self._spells = {int(v["key"]): Spell(int(v["key"]), v["id"], v["name"], v["image"]["full"])
                        for v in raw["summoner.json"]["data"].values()}
        self._items = {int(k): Item(int(k), v["name"], v["image"]["full"], int((v.get("gold") or {}).get("total") or 0))
                       for k, v in raw["item.json"]["data"].items()}

    # --- sorgular ---
    def style(self, sid: int) -> Style | None:
        return next((s for s in self.styles if s.id == sid), None)

    def perk(self, pid: int) -> Perk | None:
        return self._perks.get(pid)

    def spell(self, sid: int) -> Spell | None:
        return self._spells.get(sid)

    def item(self, iid: int) -> Item | None:
        return self._items.get(iid)

    def item_cost(self, iid) -> int | None:
        it = self._items.get(iid)
        return it.gold if it else None

    def shard_name(self, sid: int) -> str:
        s = SHARDS.get(sid)
        return (s[1] if self.lang == "tr" else s[2]) if s else str(sid)

    def shard_icon(self, sid: int) -> str:
        return "perk-images/StatMods/" + SHARDS[sid][0]

    # --- simgeler ---
    def icon_path(self, kind: str, file: str) -> Path:
        """kind: champion | item | spell | perk (perk dosya yolu runesReforged'daki 'icon')."""
        dest = self.cache / "img" / kind / file.replace("/", "_")
        if not dest.exists():
            if kind == "perk":
                url = f"{CDN}/cdn/img/{file}"
            else:
                url = f"{CDN}/cdn/{self.version}/img/{kind}/{file}"
            data = self.fetch_bytes(url)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        return dest
