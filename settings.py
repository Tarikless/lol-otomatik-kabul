"""Kullanıcı ayarları: JSON dosyasında saklanır, bozuk/eksik dosyada varsayılanlara döner."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

# İstemcinin assignedPosition adlarıyla aynı.
LANES = ["top", "jungle", "middle", "bottom", "utility"]
TOGGLES = ["accept", "ban", "pick", "runes", "spells"]
LANGS = ["tr", "en"]


def _default_picks() -> dict[str, list[int]]:
    return {
        "top": [122, 86, 875],       # Darius, Garen, Sett
        "jungle": [64, 254, 141],    # Lee Sin, Vi, Kayn
        "middle": [103, 61, 134],    # Ahri, Orianna, Syndra
        "bottom": [222, 145, 81],    # Jinx, Kai'Sa, Ezreal
        "utility": [412, 117, 111],  # Thresh, Lulu, Nautilus
    }


@dataclass
class Settings:
    lang: str = "tr"
    toggles: dict[str, bool] = field(default_factory=lambda: {k: True for k in TOGGLES})
    flash_key: str = "D"
    picks: dict[str, list[int]] = field(default_factory=_default_picks)
    bans: list[int] = field(default_factory=lambda: [157, 777, 11])  # Yasuo, Yone, Master Yi
    fallback_lane: str = "middle"
    overwrite_runes: bool = True  # rünleri doğrudan seçili sayfanın üzerine yaz
    # şampiyon id (str) -> {"primaryStyleId", "subStyleId", "selectedPerkIds": [9 id]}
    runes: dict[str, dict] = field(default_factory=dict)


def default_path() -> Path:
    base = os.environ.get("APPDATA")
    folder = Path(base) / "LoLOtomatikKabul" if base else Path.home() / ".lol-otomatik-kabul"
    return folder / "settings.json"


def _ids(v, n: int) -> list[int] | None:
    if isinstance(v, list) and len(v) == n and all(isinstance(x, int) and not isinstance(x, bool) for x in v):
        return list(v)
    return None


def _valid_rune(v) -> bool:
    return (isinstance(v, dict) and isinstance(v.get("primaryStyleId"), int) and isinstance(v.get("subStyleId"), int)
            and _ids(v.get("selectedPerkIds"), 9) is not None)


def from_dict(d: dict) -> Settings:
    s = Settings()
    if not isinstance(d, dict):
        return s
    if d.get("lang") in LANGS:
        s.lang = d["lang"]
    if d.get("flash_key") in ("D", "F"):
        s.flash_key = d["flash_key"]
    if isinstance(d.get("overwrite_runes"), bool):
        s.overwrite_runes = d["overwrite_runes"]
    if d.get("fallback_lane") in LANES:
        s.fallback_lane = d["fallback_lane"]
    for k, v in (d.get("toggles") or {}).items() if isinstance(d.get("toggles"), dict) else []:
        if k in s.toggles and isinstance(v, bool):
            s.toggles[k] = v
    for lane, v in (d.get("picks") or {}).items() if isinstance(d.get("picks"), dict) else []:
        if lane in s.picks and _ids(v, 3) is not None:
            s.picks[lane] = list(v)
    if _ids(d.get("bans"), 3) is not None:
        s.bans = list(d["bans"])
    if isinstance(d.get("runes"), dict):
        s.runes = {str(k): v for k, v in d["runes"].items() if _valid_rune(v)}
    return s


def load(path: Path | None = None) -> Settings:
    path = Path(path) if path else default_path()
    try:
        return from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return Settings()


def save(s: Settings, path: Path | None = None) -> None:
    path = Path(path) if path else default_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(s), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
