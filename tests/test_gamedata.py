import pytest

from gamedata import GameData, GameDataError

CHAMPS = {"data": {
    "Darius": {"id": "Darius", "key": "122", "name": "Darius", "image": {"full": "Darius.png"}},
    "MonkeyKing": {"id": "MonkeyKing", "key": "62", "name": "Wukong", "image": {"full": "MonkeyKing.png"}},
}}
RUNES = [
    {"id": 8000, "name": "İsabet", "icon": "perk-images/Styles/7201_Precision.png", "slots": [
        {"runes": [{"id": 8010, "name": "Yenilmez", "icon": "perk-images/Styles/Precision/Conqueror/Conqueror.png"}]},
        {"runes": [{"id": 9111, "name": "Zafer", "icon": "a.png"}]},
        {"runes": [{"id": 9104, "name": "Efsane: Çeviklik", "icon": "b.png"}]},
        {"runes": [{"id": 8299, "name": "Son Direniş", "icon": "c.png"}]},
    ]},
]
SPELLS = {"data": {"SummonerFlash": {"id": "SummonerFlash", "key": "4", "name": "Sıçra", "image": {"full": "SummonerFlash.png"}}}}
ITEMS = {"data": {"1055": {"name": "Doran'ın Kılıcı", "image": {"full": "1055.png"}, "gold": {"total": 450}},
                  "2003": {"name": "Can İksiri", "image": {"full": "2003.png"}}}}


class FakeNet:
    def __init__(self):
        self.down = False
        self.urls = []

    def json(self, url):
        if self.down:
            raise OSError("ağ yok")
        self.urls.append(url)
        if url.endswith("versions.json"):
            return ["16.24.1", "16.23.1"]
        name = url.rsplit("/", 1)[1]
        return {"champion.json": CHAMPS, "runesReforged.json": RUNES, "summoner.json": SPELLS, "item.json": ITEMS}[name]

    def bytes(self, url):
        if self.down:
            raise OSError("ağ yok")
        self.urls.append(url)
        return b"PNG"


def make(tmp_path, net, lang="tr"):
    return GameData(tmp_path, lang, fetch_json=net.json, fetch_bytes=net.bytes)


def test_load_uses_locale_and_latest_version(tmp_path):
    net = FakeNet()
    gd = make(tmp_path, net)
    gd.load()
    assert gd.version == "16.24.1"
    assert any("/16.24.1/data/tr_TR/champion.json" in u for u in net.urls)
    assert gd.champ_by_id[62].name == "Wukong" and gd.champ_by_id[62].key == "MonkeyKing"
    assert gd.champ_by_alias["monkeyking"].id == 62
    assert [c.name for c in gd.champions] == ["Darius", "Wukong"]


def test_english_locale(tmp_path):
    net = FakeNet()
    make(tmp_path, net, "en").load()
    assert any("/data/en_US/" in u for u in net.urls)


def test_runes_spells_items(tmp_path):
    gd = make(tmp_path, FakeNet())
    gd.load()
    st = gd.style(8000)
    assert st.keystones[0].name == "Yenilmez" and [r[0].id for r in st.rows] == [9111, 9104, 8299]
    assert gd.perk(9111).name == "Zafer"
    assert gd.spell(4).name == "Sıçra"
    assert gd.item(1055).name == "Doran'ın Kılıcı"
    assert gd.item_cost(1055) == 450 and gd.item_cost(2003) == 0 and gd.item_cost(424242) is None
    assert gd.shard_name(5008) == "Uyarlanır Kuvvet"


def test_offline_uses_cache(tmp_path):
    net = FakeNet()
    make(tmp_path, net).load()
    net.down = True
    gd = make(tmp_path, net)
    gd.load()
    assert gd.version == "16.24.1" and gd.champ_by_id[122].name == "Darius"


def test_offline_without_cache_raises(tmp_path):
    net = FakeNet()
    net.down = True
    with pytest.raises(GameDataError):
        make(tmp_path, net).load()


def test_icon_is_downloaded_once(tmp_path):
    net = FakeNet()
    gd = make(tmp_path, net)
    gd.load()
    p1 = gd.icon_path("champion", "Darius.png")
    n = len(net.urls)
    p2 = gd.icon_path("champion", "Darius.png")
    assert p1 == p2 and p1.read_bytes() == b"PNG" and len(net.urls) == n
    assert gd.icon_path("perk", "a.png").exists()
    assert any(u.endswith("/cdn/img/a.png") for u in net.urls)
