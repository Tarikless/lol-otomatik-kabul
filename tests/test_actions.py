from accepter import execute
from champselect import Action

CS = "/lol-champ-select/v1/session"


class Rec:
    def __init__(self, patch_status=204):
        self.patch_status = patch_status
        self.calls = []

    def request(self, method, path, body=None):
        self.calls.append((method, path, body))
        return (self.patch_status if method == "PATCH" else 204), None


def test_hover_only_sets_champion():
    c = Rec()
    execute(c, Action("hover", 10, 103))
    assert c.calls == [("PATCH", f"{CS}/actions/10", {"championId": 103})]


def test_lock_sets_champion_and_completes_in_one_request():
    for kind in ("lock", "ban_lock"):
        c = Rec()
        execute(c, Action(kind, 3, 157))
        assert c.calls == [("PATCH", f"{CS}/actions/3", {"championId": 157, "completed": True})]


def test_lock_falls_back_to_complete_endpoint():
    c = Rec(patch_status=500)
    execute(c, Action("lock", 10, 103))
    assert c.calls[-1] == ("POST", f"{CS}/actions/10/complete", None)


def test_log_records_status(tmp_path):
    lines = []
    c = Rec(patch_status=400)
    execute(c, Action("ban_lock", 1, 777), log=lines.append)
    assert any("ban_lock" in l and "400" in l for l in lines)
