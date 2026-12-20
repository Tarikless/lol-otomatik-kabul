from runes import PREFIX, apply_runes, apply_spells

PAGE = {"primaryStyleId": 8000, "subStyleId": 8400, "selectedPerkIds": [8010, 9111, 9104, 8299, 8444, 8473, 5005, 5008, 5001]}


class FakeLcu:
    def __init__(self, pages, owned=3, post_status=200):
        self.pages = pages
        self.owned = owned
        self.post_status = post_status
        self.calls = []

    def request(self, method, path, body=None):
        self.calls.append((method, path, body))
        if (method, path) == ("GET", "/lol-perks/v1/pages"):
            return 200, self.pages
        if (method, path) == ("GET", "/lol-perks/v1/inventory"):
            return 200, {"ownedPageCount": self.owned}
        if method == "DELETE":
            pid = int(path.rsplit("/", 1)[1])
            self.pages = [p for p in self.pages if p["id"] != pid]
            return 204, None
        if (method, path) == ("POST", "/lol-perks/v1/pages"):
            return self.post_status, {"id": 99}
        return 204, None


def user_page(pid, name):
    return {"id": pid, "name": name, "isDeletable": True, "isEditable": True}


def test_replaces_only_our_own_page():
    lcu = FakeLcu([user_page(1, "Benim sayfam"), user_page(2, PREFIX + "Ahri"), {"id": 50, "name": "Default", "isDeletable": False}])
    assert apply_runes(lcu, PAGE, "Darius") == "cs_runes_ok"
    deletes = [c for c in lcu.calls if c[0] == "DELETE"]
    assert deletes == [("DELETE", "/lol-perks/v1/pages/2", None)]
    post = [c for c in lcu.calls if c[0] == "POST"][0]
    assert post[2] == {**PAGE, "name": PREFIX + "Darius", "current": True}


def test_full_without_our_page_deletes_nothing():
    lcu = FakeLcu([user_page(1, "A"), user_page(2, "B"), user_page(3, "C")], owned=3)
    assert apply_runes(lcu, PAGE, "Darius") == "cs_runes_full"
    assert not [c for c in lcu.calls if c[0] in ("DELETE", "POST")]


def test_post_failure_reported():
    lcu = FakeLcu([], post_status=400)
    assert apply_runes(lcu, PAGE, "Darius") == "cs_runes_err"


def test_flash_goes_on_chosen_key():
    lcu = FakeLcu([])
    apply_spells(lcu, [14, 4], "D")
    apply_spells(lcu, [4, 14], "F")
    apply_spells(lcu, [6, 12], "D")  # Sıçra yoksa sıra korunur
    bodies = [c[2] for c in lcu.calls if c[1] == "/lol-champ-select/v1/session/my-selection"]
    assert bodies == [{"spell1Id": 4, "spell2Id": 14}, {"spell1Id": 14, "spell2Id": 4}, {"spell1Id": 6, "spell2Id": 12}]
    assert all(c[0] == "PATCH" for c in lcu.calls)


def test_spells_need_two():
    lcu = FakeLcu([])
    apply_spells(lcu, [], "D")
    assert lcu.calls == []


class CurrentLcu(FakeLcu):
    def __init__(self, pages, current, **kw):
        super().__init__(pages, **kw)
        self.current = current

    def request(self, method, path, body=None):
        if (method, path) == ("GET", "/lol-perks/v1/currentpage"):
            self.calls.append((method, path, body))
            return 200, self.current
        return super().request(method, path, body)


def test_full_overwrites_selected_page_when_allowed():
    pages = [user_page(1, "A"), user_page(2, "B"), user_page(3, "C")]
    lcu = CurrentLcu(pages, current=pages[1], owned=3)
    assert apply_runes(lcu, PAGE, "Darius", overwrite_current=True) == "cs_runes_ok"
    assert [c for c in lcu.calls if c[0] == "DELETE"] == [("DELETE", "/lol-perks/v1/pages/2", None)]
    assert [c[2]["name"] for c in lcu.calls if c[0] == "POST"] == [PREFIX + "Darius"]


def test_full_with_undeletable_selected_page_does_nothing():
    pages = [user_page(1, "A"), user_page(2, "B"), user_page(3, "C")]
    preset = {"id": 50, "name": "Riot", "isDeletable": False}
    lcu = CurrentLcu(pages + [preset], current=preset, owned=3)
    assert apply_runes(lcu, PAGE, "Darius", overwrite_current=True) == "cs_runes_full"
    assert not [c for c in lcu.calls if c[0] in ("DELETE", "POST")]


def test_overwrite_replaces_selected_page_even_with_free_slots():
    pages = [user_page(1, "A"), user_page(2, "B")]
    lcu = CurrentLcu(pages, current=pages[0], owned=5)
    assert apply_runes(lcu, PAGE, "Ahri", overwrite_current=True) == "cs_runes_ok"
    assert [c for c in lcu.calls if c[0] == "DELETE"] == [("DELETE", "/lol-perks/v1/pages/1", None)]
    assert len([c for c in lcu.calls if c[0] == "POST"]) == 1


def test_overwrite_when_selected_is_our_page_touches_no_other_page():
    pages = [user_page(1, "A"), user_page(7, PREFIX + "Zed")]
    lcu = CurrentLcu(pages, current=pages[1], owned=2)
    assert apply_runes(lcu, PAGE, "Ahri", overwrite_current=True) == "cs_runes_ok"
    assert [c for c in lcu.calls if c[0] == "DELETE"] == [("DELETE", "/lol-perks/v1/pages/7", None)]


def test_overwrite_with_preset_selected_uses_free_slot():
    preset = {"id": 50, "name": "Riot", "isDeletable": False}
    lcu = CurrentLcu([user_page(1, "A"), preset], current=preset, owned=3)
    assert apply_runes(lcu, PAGE, "Ahri", overwrite_current=True) == "cs_runes_ok"
    assert not [c for c in lcu.calls if c[0] == "DELETE"]
