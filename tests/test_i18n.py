import re

import i18n


def test_every_key_has_both_languages():
    assert set(i18n.STRINGS["tr"]) == set(i18n.STRINGS["en"])


def test_placeholders_match_between_languages():
    for k, tr in i18n.STRINGS["tr"].items():
        en = i18n.STRINGS["en"][k]
        assert set(re.findall(r"\{(\w+)\}", tr)) == set(re.findall(r"\{(\w+)\}", en)), k


def test_t_formats_and_falls_back():
    assert i18n.t("lane_top", "tr") == "Üst koridor"
    assert i18n.t("lane_top", "en") == "Top lane"
    assert i18n.t("lane_top", "xx") == "Üst koridor"
    assert i18n.t("no_such_key", "en") == "no_such_key"
