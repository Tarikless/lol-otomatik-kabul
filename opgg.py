"""op.gg'den rün, build, counter ve uyum verisi.

op.gg'nin resmi bir API'si yok; sayfalar Next.js ile çiziliyor ve verinin kendisi sayfaya
`self.__next_f.push([1, "..."])` parçaları olarak gömülü (React Server Components akışı). Burada o akış
satırlara ayrılıp JSON olarak okunuyor. op.gg sayfayı değiştirirse OpggError fırlatılır; uygulama sadece
öneri panellerinde "alınamadı" der.
"""
from __future__ import annotations

import json
import re
import ssl
import time
import urllib.request
from dataclasses import dataclass, field

BASE = "https://op.gg/lol/champions"
# İstemcinin koridor adları -> op.gg'ninkiler
LANE_TO_OPGG = {"top": "top", "jungle": "jungle", "middle": "mid", "bottom": "adc", "utility": "support"}
OPGG_TO_LANE = {v: k for k, v in LANE_TO_OPGG.items()}
_POS_NAMES = {"TOP": "top", "JUNGLE": "jungle", "MID": "mid", "MIDDLE": "mid", "ADC": "adc", "BOTTOM": "adc",
              "SUPPORT": "support", "UTILITY": "support"}


class OpggError(Exception):
    """op.gg'ye ulaşılamadı ya da sayfa beklenen biçimde değil."""


def _http(url: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) lol-otomatik-kabul",
        "Accept-Language": "en-US,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=15, context=ssl.create_default_context()) as r:
        return r.read().decode("utf-8", errors="replace")


@dataclass(frozen=True)
class RunePage:
    primary: int
    sub: int
    perks: list = field(hash=False)  # 9 id: ana ağaç 4, ikincil 2, parça 3
    play: int
    win_rate: float  # yüzde


@dataclass(frozen=True)
class Build:
    spells: list = field(hash=False)
    starter: list = field(hash=False)
    core: list = field(hash=False)
    boots: int | None
    late: list = field(hash=False)
    skills: list = field(hash=False)
    win_rate: float
    play: int


@dataclass(frozen=True)
class Matchup:
    alias: str
    my_win_rate: float  # yüzde, benim açımdan
    play: int


# ---------- RSC akışı ----------
_PUSH = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')
_ROW = re.compile(r"([0-9a-f]+):")


def rsc_text(html: str) -> str:
    parts = _PUSH.findall(html)
    if not parts:
        raise OpggError("sayfada veri akışı yok")
    return "".join(json.loads(p) for p in parts)


def rsc_rows(text: str) -> list:
    """Akışı 'id:json' satırlarına ayırır; JSON olmayan satırlar (modül başvuruları vb.) atlanır."""
    dec = json.JSONDecoder()
    out, i, n = [], 0, len(text)
    while i < n:
        m = _ROW.match(text, i)
        if m:
            try:
                obj, end = dec.raw_decode(text, m.end())
                out.append(obj)
                i = end
                continue
            except ValueError:
                pass
        j = text.find("\n", i)
        i = n if j < 0 else j + 1
    return out


def _elements(o, found: list) -> list:
    """React öğeleri: ["$", tip, anahtar, özellikler]."""
    if isinstance(o, list):
        if len(o) == 4 and o[0] == "$" and isinstance(o[1], str):
            found.append(o)
        for x in o:
            _elements(x, found)
    elif isinstance(o, dict):
        for x in o.values():
            _elements(x, found)
    return found


def _tokens(o, out: list) -> list:
    """Bir öğenin altındaki metinler ve (metaType, metaId, extraData) üçlüleri, sırayla."""
    if isinstance(o, str):
        out.append(o)
    elif isinstance(o, list):
        for x in o:
            _tokens(x, out)
    elif isinstance(o, dict):
        if "metaType" in o and "metaId" in o:
            out.append((o["metaType"], o["metaId"], o.get("extraData")))
        for k, v in o.items():
            if isinstance(v, (list, dict)):
                _tokens(v, out)
            elif k == "children" and isinstance(v, str):
                out.append(v)
    return out


_PCT = re.compile(r"^(\d+(?:\.\d+)?)%$")
_GAMES = re.compile(r"^([\d,]+) games?$")


@dataclass
class _Row:
    key: str | None
    ids: list
    kind: str | None
    pcts: list
    games: int | None

    @property
    def win(self) -> float | None:
        # Biçim: [seçilme %, maç, kazanma %]
        return self.pcts[1] if len(self.pcts) >= 2 and self.games is not None else None


def _table_rows(rows: list) -> list[_Row]:
    out = []
    for el in _elements(rows, []):
        if el[1] != "tr":
            continue
        toks = _tokens(el[3], [])
        metas = [t for t in toks if isinstance(t, tuple)]
        texts = [t for t in toks if isinstance(t, str)]
        pcts = [float(m.group(1)) for m in (_PCT.match(t) for t in texts) if m]
        games = next((int(m.group(1).replace(",", "")) for m in (_GAMES.match(t) for t in texts) if m), None)
        kind = metas[0][0] if metas else None
        out.append(_Row(el[2] if isinstance(el[2], str) else None, [m[1] for m in metas], kind, pcts, games))
    return out


def _best(rows: list[_Row], share: float = 0.2) -> _Row | None:
    """Yeterince oynanmış (en popülerin en az %20'si) satırlar içinde kazanma oranı en yüksek olan."""
    rated = [r for r in rows if r.win is not None]
    if not rated:
        return None
    top = max(r.games for r in rated)
    pool = [r for r in rated if r.games >= share * top]
    return max(pool, key=lambda r: r.win)


def _find_array(text: str, key: str) -> list:
    dec = json.JSONDecoder()
    for m in re.finditer(re.escape(f'"{key}":['), text):
        try:
            arr, _ = dec.raw_decode(text, m.end() - 1)
            return arr
        except ValueError:
            continue
    return []


# ---------- ana sınıf ----------
class Opgg:
    def __init__(self, fetch_html=_http, ttl: float = 6 * 3600, clock=time.monotonic):
        self.fetch_html = fetch_html
        self.ttl = ttl
        self.clock = clock
        self._cache: dict[str, tuple[float, str]] = {}

    def _text(self, path: str) -> str:
        url = f"{BASE}/{path}"
        hit = self._cache.get(url)
        if hit and self.clock() - hit[0] < self.ttl:
            return hit[1]
        try:
            html = self.fetch_html(url)
        except OSError as e:
            raise OpggError(f"op.gg'ye ulaşılamadı: {e}") from e
        text = rsc_text(html)
        self._cache[url] = (self.clock(), text)
        return text

    def rune_pages(self, alias: str, pos: str, n: int = 3) -> list[RunePage]:
        builds = []
        for page in _find_array(self._text(f"{alias}/runes/{pos}"), "rune_pages"):
            if not isinstance(page, dict):
                continue
            for b in page.get("builds") or []:
                if isinstance(b, dict):
                    builds.append((b, page))
        out = []
        for b, page in sorted(builds, key=lambda x: x[0].get("play") or 0, reverse=True):
            data = b.get("importClientData") if isinstance(b.get("importClientData"), dict) else None
            if data:
                perks, primary, sub = data["selectedPerkIds"], data["primaryStyleId"], data["subStyleId"]
            else:
                act = lambda rows: [r["id"] for row in rows or [] for r in row if r.get("isActive")]
                perks = act(b.get("main_runes")) + act(b.get("sub_runes")) + [x[0]["id"] if isinstance(x[0], dict) else x[0] for x in b.get("shards") or [] if x]
                primary, sub = b["primary_perk_style"]["id"], b["perk_sub_style"]["id"]
            if len(perks) != 9:
                continue
            wr = b.get("win_rate", page.get("win_rate", 0)) or 0
            out.append(RunePage(primary, sub, list(perks), int(b.get("play") or 0), round(wr * 100 if wr <= 1 else wr, 2)))
            if len(out) == n:
                break
        if not out:
            raise OpggError("rün verisi yok")
        return out

    def build(self, alias: str, pos: str) -> Build:
        rows = _table_rows(rsc_rows(self._text(f"{alias}/build/{pos}")))
        group = lambda p: [r for r in rows if r.key and r.key.startswith(p)]
        core = _best(group("core_items_"))
        if core is None:
            raise OpggError("build verisi yok")
        starter = _best(group("starter_items_"))
        boots = _best(group("boots_"))
        spells = _best([r for r in rows if r.kind == "spell" and len(r.ids) == 2])
        late = []
        for depth in (4, 5, 6):
            for r in group(f"depth_{depth}_item_"):
                iid = r.ids[0] if r.ids else None
                if iid and iid not in core.ids and iid not in late:
                    late.append(iid)
                    break
        text = self._text(f"{alias}/build/{pos}")
        skills = []
        for m in re.finditer(r'"metaType":"skill","metaId":"[^"]*","extraData":"([QWER])"', text):
            if m.group(1) not in skills:
                skills.append(m.group(1))
        return Build(spells.ids if spells else [], starter.ids if starter else [], core.ids,
                     boots.ids[0] if boots and boots.ids else None, late, skills[:3], core.win, core.games)

    def counters(self, alias: str, pos: str, n: int = 5, min_games: int = 200) -> list[Matchup]:
        text = self._text(f"{alias}/counters/{pos}")
        data = None
        for m in re.finditer(r'\{"data":\[\{"play":', text):
            try:
                data = json.JSONDecoder().raw_decode(text, m.start())[0]["data"]
                break
            except ValueError:
                continue
        if not data:
            raise OpggError("counter verisi yok")
        rows = [d for d in data if isinstance(d, dict) and (d.get("play") or 0) >= min_games and d.get("champion")]
        # win_rate rakibin (alias'ın) oranı: benimki 100 - o.
        rows.sort(key=lambda d: d["win_rate"])
        return [Matchup(d["champion"]["key"], round(100 - d["win_rate"], 2), d["play"]) for d in rows[:n]]

    def synergies(self, alias: str, my_pos: str, n: int = 5, min_games: int = 200) -> list[Matchup]:
        text = self._text(f"{alias}/synergies")
        m = re.search(r'"synergyPosition":"' + re.escape(my_pos) + r'","data":', text)
        if not m:
            raise OpggError("uyum verisi yok")
        arr = json.JSONDecoder().raw_decode(text, m.end())[0]
        rows = [d for d in arr if (d.get("play") or 0) >= min_games]
        rows.sort(key=lambda d: d["win_rate"], reverse=True)
        return [Matchup(d["synergy_champion_key"], round(d["win_rate"] * 100, 2), d["play"]) for d in rows[:n]]

    def main_position(self, alias: str) -> str:
        arr = _find_array(self._text(f"{alias}/build"), "positions")
        best = max((p for p in arr if isinstance(p, dict) and p.get("name") in _POS_NAMES),
                   key=lambda p: float(str(p.get("percentage", "0")).rstrip("%") or 0), default=None)
        if best is None:
            raise OpggError("koridor verisi yok")
        return _POS_NAMES[best["name"]]
