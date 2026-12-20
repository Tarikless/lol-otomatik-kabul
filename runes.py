"""Rün sayfası ve sihirdar büyülerini istemciye yükleme.

Varsayılan (kullanıcının seçimi, ayarla kapatılabilir): rünler o an seçili sayfanın yerine yazılır.
Ayar kapalıyken kullanıcının sayfalarına dokunulmaz: yalnızca adı PREFIX ile başlayan, bu uygulamanın
oluşturduğu sayfa silinip yeniden oluşturulur; yer yoksa hiçbir şey silinmez.
"""
from __future__ import annotations

PREFIX = "LoL Auto: "
FLASH = 4


def apply_runes(client, page: dict, champion_name: str, overwrite_current: bool = False,
                log=lambda line: None) -> str:
    """Döner: i18n durum anahtarı (cs_runes_ok | cs_runes_full | cs_runes_err).

    overwrite_current (kullanıcının ayarı): rünler doğrudan o an seçili sayfanın yerine yazılır
    (seçili sayfa silinemiyorsa, Riot'un hazır sayfaları gibi, boş yer varsa yeni sayfa açılır).
    Kapalıyken yalnızca bu uygulamanın PREFIX ile başlayan sayfası değiştirilir.
    """
    status, pages = client.request("GET", "/lol-perks/v1/pages")
    log(f"  rün GET pages -> {status} {len(pages) if isinstance(pages, list) else pages!r:.200}")
    if status != 200 or not isinstance(pages, list):
        return "cs_runes_err"
    current = None
    if overwrite_current:
        st, cur = client.request("GET", "/lol-perks/v1/currentpage")
        log(f"  rün GET currentpage -> {st} id={cur.get('id') if isinstance(cur, dict) else None} "
            f"silinebilir={cur.get('isDeletable') if isinstance(cur, dict) else None}")
        if st == 200 and isinstance(cur, dict) and cur.get("isDeletable") and "id" in cur:
            current = cur
    ours = lambda p: str(p.get("name", "")).startswith(PREFIX) and p.get("isDeletable", True)
    for p in [p for p in pages if ours(p) or (current is not None and p.get("id") == current["id"])]:
        st, _ = client.request("DELETE", f"/lol-perks/v1/pages/{p['id']}")
        log(f"  rün DELETE {p['id']} -> {st}")
        pages = [x for x in pages if x is not p]
    status, inv = client.request("GET", "/lol-perks/v1/inventory")
    owned = inv.get("ownedPageCount") if status == 200 and isinstance(inv, dict) else None
    used = sum(1 for p in pages if p.get("isDeletable"))
    log(f"  rün inventory -> {status} sahip={owned} kullanılan={used}")
    if owned is not None and used >= owned:
        return "cs_runes_full"
    body = {
        "name": PREFIX + champion_name,
        "primaryStyleId": page["primaryStyleId"],
        "subStyleId": page["subStyleId"],
        "selectedPerkIds": list(page["selectedPerkIds"]),
        "current": True,
    }
    status, resp = client.request("POST", "/lol-perks/v1/pages", body)
    log(f"  rün POST {body} -> {status} {resp!r:.300}")
    return "cs_runes_ok" if 200 <= status < 300 else "cs_runes_err"


def apply_spells(client, spells: list[int], flash_key: str) -> None:
    """Sıçra varsa seçilen tuşa (D = 1. büyü, F = 2. büyü) yerleşir; yoksa op.gg sırası korunur."""
    if len(spells) != 2:
        return
    a, b = spells
    if FLASH in spells:
        other = b if a == FLASH else a
        a, b = (FLASH, other) if flash_key == "D" else (other, FLASH)
    client.request("PATCH", "/lol-champ-select/v1/session/my-selection", {"spell1Id": a, "spell2Id": b})
