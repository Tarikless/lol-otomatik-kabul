"""Rün düzenleyici durumu <-> istemci rün sayfası dönüşümü (pencere dışı saf mantık)."""
import pytest

pytest.importorskip("PIL.ImageTk")
pytest.importorskip("tkinter")

from gamedata import Perk, Style  # noqa: E402
from ui.runes_tab import model_to_page, page_to_model  # noqa: E402


def style(sid, base):
    ks = [Perk(base + i, f"k{i}", "") for i in range(4)]
    rows = [[Perk(base + 10 * (r + 1) + i, f"r{r}{i}", "") for i in range(3)] for r in range(3)]
    return Style(sid, str(sid), "", ks, rows)


class GD:
    styles = [style(8000, 100), style(8400, 500)]

    def style(self, sid):
        return next((s for s in self.styles if s.id == sid), None)


def test_round_trip_keeps_every_choice():
    page = {"primaryStyleId": 8000, "subStyleId": 8400,
            "selectedPerkIds": [102, 111, 122, 130, 512, 531, 5005, 5010, 5013]}
    m = page_to_model(GD(), page)
    assert m == {"pt": 8000, "ks": 2, "p": [1, 2, 0], "st": 8400, "s": {0: 2, 2: 1}, "sh": [1, 1, 1]}
    assert model_to_page(GD(), m) == page


def test_empty_page_gives_complete_default():
    m = page_to_model(GD(), None)
    assert len(model_to_page(GD(), m)["selectedPerkIds"]) == 9
