import pytest

pytest.importorskip("PIL.ImageTk")
pytest.importorskip("tkinter")

from ui.icons import IconCache  # noqa: E402


class FakeRoot:
    def after(self, ms, fn):
        pass


def test_same_refresh_runs_once_per_batch():
    cache = IconCache(FakeRoot(), gamedata=None)
    calls = []

    def refresh():
        calls.append(1)

    for key in [("perk", "a.png"), ("perk", "b.png"), ("perk", "c.png")]:
        cache._pending[key] = [refresh, refresh]
        cache._done.put(key)
    cache._poll()
    assert calls == [1]
