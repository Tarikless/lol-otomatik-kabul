import json

import settings
from settings import LANES, Settings


def test_defaults_have_every_lane_and_all_toggles_on():
    s = Settings()
    assert list(s.picks) == LANES
    assert all(len(v) == 3 for v in s.picks.values())
    assert len(s.bans) == 3
    assert s.toggles == {"accept": True, "ban": True, "pick": True, "runes": True, "spells": True}
    assert s.lang == "tr" and s.flash_key == "D" and s.fallback_lane == "middle"


def test_save_then_load_round_trip(tmp_path):
    p = tmp_path / "settings.json"
    s = Settings()
    s.lang = "en"
    s.flash_key = "F"
    s.picks["top"] = [122, 86, 875]
    s.runes["122"] = {"primaryStyleId": 8000, "subStyleId": 8400, "selectedPerkIds": [8010, 9111, 9104, 8299, 8444, 8473, 5005, 5008, 5001]}
    s.toggles["ban"] = False
    settings.save(s, p)
    back = settings.load(p)
    assert back == s


def test_load_broken_file_gives_defaults(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text("{not json", encoding="utf-8")
    assert settings.load(p) == Settings()


def test_load_missing_keys_are_filled(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"lang": "en", "toggles": {"ban": False}, "picks": {"top": [1, 2, 3]}}), encoding="utf-8")
    s = settings.load(p)
    assert s.lang == "en"
    assert s.toggles["ban"] is False and s.toggles["accept"] is True
    assert s.picks["top"] == [1, 2, 3]
    assert s.picks["middle"] == Settings().picks["middle"]


def test_load_rejects_bad_values(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"lang": "xx", "flash_key": "Q", "picks": {"top": "nope"}, "bans": [1]}), encoding="utf-8")
    s = settings.load(p)
    d = Settings()
    assert (s.lang, s.flash_key, s.picks["top"], s.bans) == (d.lang, d.flash_key, d.picks["top"], d.bans)


def test_missing_file_gives_defaults(tmp_path):
    assert settings.load(tmp_path / "yok.json") == Settings()


def test_overwrite_runes_default_on_and_loaded(tmp_path):
    assert Settings().overwrite_runes is True
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"overwrite_runes": False}), encoding="utf-8")
    assert settings.load(p).overwrite_runes is False
