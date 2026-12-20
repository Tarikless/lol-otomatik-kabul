"""op.gg ayrıştırıcı testleri: kaydedilmiş gerçek sayfalar (Darius üst, Jinx sinerji; yama 16.24)."""
import gzip
from pathlib import Path

import pytest

from opgg import Opgg, OpggError, rsc_text

FIX = Path(__file__).parent / "fixtures"


def page(name: str) -> str:
    return gzip.decompress((FIX / f"opgg_{name}.html.gz").read_bytes()).decode("utf-8")


PAGES = {
    "/darius/runes/top": "runes",
    "/darius/build/top": "build",
    "/darius/counters/top": "counters",
    "/jinx/synergies": "syn",
    "/darius/build": "build",
}


class FakeWeb:
    def __init__(self):
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        for suffix, name in PAGES.items():
            if url.endswith(suffix):
                return page(name)
        raise OSError("404 " + url)


@pytest.fixture
def op():
    return Opgg(fetch_html=FakeWeb())


def test_rsc_text_rejects_non_opgg_html():
    with pytest.raises(OpggError):
        rsc_text("<html><body>bakımda</body></html>")


def test_rune_pages_are_top3_by_play(op):
    pages = op.rune_pages("darius", "top")
    assert [p.play for p in pages] == [14782, 12813, 6406]
    first = pages[0]
    assert first.primary == 8200 and first.perks[0] == 8230 and len(first.perks) == 9
    assert 0 < first.win_rate < 100


def test_build_picks_highest_win_rate_rows(op):
    b = op.build("darius", "top")
    assert b.core == [3142, 3742, 6333]
    assert (b.win_rate, b.play) == (59.2, 4456)
    assert b.starter == [1055, 2003]
    assert b.boots == 3111
    assert b.spells == [4, 14]
    assert b.skills == ["Q", "E", "W"]
    assert b.late == [4401, 3053, 3026]


def test_counters_are_my_win_rate_best_first(op):
    cs = op.counters("darius", "top")
    assert len(cs) == 5
    assert cs[0].alias == "warwick" and cs[0].my_win_rate == pytest.approx(57.57) and cs[0].play == 403
    assert all(c.play >= 200 for c in cs)
    assert [c.my_win_rate for c in cs] == sorted([c.my_win_rate for c in cs], reverse=True)


def test_synergies_for_my_position(op):
    syn = op.synergies("jinx", "support")
    assert [s.alias for s in syn] == ["braum", "thresh", "blitzcrank", "soraka", "nami"]
    assert syn[0].my_win_rate == pytest.approx(54.03, abs=0.01)


def test_main_position(op):
    assert op.main_position("darius") == "top"


def test_cache_avoids_second_request():
    web = FakeWeb()
    op = Opgg(fetch_html=web)
    op.counters("darius", "top")
    op.counters("darius", "top")
    assert len(web.calls) == 1


def test_network_error_becomes_opgg_error():
    def down(url):
        raise OSError("ağ yok")
    with pytest.raises(OpggError):
        Opgg(fetch_html=down).counters("darius", "top")


def test_page_without_data_raises(op):
    op.fetch_html = lambda url: '<script>self.__next_f.push([1,"0:[]\\n"])</script>'
    with pytest.raises(OpggError):
        op.build("garen", "top")
