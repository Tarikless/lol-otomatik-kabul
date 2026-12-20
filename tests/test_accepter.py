from accepter import AutoAccepter
from lcu import Credentials, LcuError

ACCEPT = ("POST", "/lol-matchmaking/v1/ready-check/accept")


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeLcu:
    """phase ve player_response test içinden değiştirilebilir; down=True bağlantı hatası verir."""

    def __init__(self):
        self.phase = "Lobby"
        self.player_response = "None"
        self.down = False
        self.calls = []

    def request(self, method, path):
        if self.down:
            raise LcuError("kapalı")
        self.calls.append((method, path))
        if path == "/lol-gameflow/v1/gameflow-phase":
            return 200, self.phase
        if path == "/lol-matchmaking/v1/ready-check":
            return 200, {"state": "InProgress", "playerResponse": self.player_response}
        if (method, path) == ACCEPT:
            self.player_response = "Accepted"
            return 204, None
        return 404, None


def make(lcu, creds=Credentials(1, "p"), delay=2.5):
    clock = FakeClock()
    state = {"creds": creds}
    acc = AutoAccepter(find=lambda: state["creds"], make_client=lambda c: lcu, delay=delay, clock=clock)
    return acc, clock, state


def test_waits_for_client_when_not_running():
    acc, _, _ = make(FakeLcu(), creds=None)
    assert acc.tick() == "İstemci bekleniyor…"


def test_accepts_once_after_delay():
    lcu = FakeLcu()
    acc, clock, _ = make(lcu)
    assert acc.tick() == "Lobide"
    lcu.phase = "ReadyCheck"
    assert acc.tick().startswith("Maç bulundu! 3 sn")
    clock.t = 2.0
    acc.tick()
    assert ACCEPT not in lcu.calls
    clock.t = 2.6
    assert acc.tick() == "Maç kabul edildi ✔"
    clock.t = 3.6
    assert acc.tick() == "Maç kabul edildi ✔"
    assert lcu.calls.count(ACCEPT) == 1


def test_user_declines_during_delay():
    lcu = FakeLcu()
    acc, clock, _ = make(lcu)
    lcu.phase = "ReadyCheck"
    acc.tick()
    lcu.player_response = "Declined"
    clock.t = 5
    assert acc.tick() == "Maçı reddettin"
    assert ACCEPT not in lcu.calls


def test_disabled_does_not_accept():
    lcu = FakeLcu()
    acc, clock, _ = make(lcu)
    acc.enabled = False
    lcu.phase = "ReadyCheck"
    clock.t = 10
    assert acc.tick() == "Maç bulundu (otomatik kabul kapalı)"
    clock.t = 20
    acc.tick()
    assert ACCEPT not in lcu.calls


def test_new_ready_check_restarts_delay():
    lcu = FakeLcu()
    acc, clock, _ = make(lcu)
    lcu.phase = "ReadyCheck"
    acc.tick()
    lcu.phase = "Matchmaking"  # biri reddetti, sıraya geri döndük
    clock.t = 10
    assert acc.tick() == "Sırada, maç aranıyor…"
    lcu.phase = "ReadyCheck"
    acc.tick()
    clock.t = 11
    acc.tick()
    assert ACCEPT not in lcu.calls  # yeni maç için sayaç sıfırdan başlamalı
    clock.t = 12.6
    acc.tick()
    assert ACCEPT in lcu.calls


def test_client_closes_then_comes_back():
    lcu = FakeLcu()
    acc, _, state = make(lcu)
    assert acc.tick() == "Lobide"
    lcu.down = True
    assert acc.tick() == "İstemci bekleniyor…"
    state["creds"] = None
    assert acc.tick() == "İstemci bekleniyor…"
    lcu.down = False
    state["creds"] = Credentials(2, "q")
    lcu.phase = "ChampSelect"
    assert acc.tick() == "Şampiyon seçimi"


def test_unknown_phase_shown_raw():
    lcu = FakeLcu()
    lcu.phase = "SomethingNew"
    acc, _, _ = make(lcu)
    assert acc.tick() == "Durum: SomethingNew"


# ---- şampiyon seçimi ----
from opgg import Build
from settings import Settings

SESSION = {
    "gameId": 7, "localPlayerCellId": 2,
    "myTeam": [{"cellId": 2, "assignedPosition": "middle", "championId": 0, "championPickIntent": 0}],
    "theirTeam": [{"cellId": 6, "championId": 122}],
    "actions": [[{"id": 10, "actorCellId": 2, "type": "pick", "championId": 0, "completed": False, "isInProgress": False, "isAllyAction": True}]],
    "bans": {"myTeamBans": [], "theirTeamBans": []},
    "timer": {"adjustedTimeLeftInPhase": 30000},
}
PAGE = {"primaryStyleId": 8100, "subStyleId": 8200, "selectedPerkIds": [8112, 8143, 8140, 8135, 8226, 8210, 5008, 5008, 5001]}


class CsLcu:
    def __init__(self):
        import copy
        self.session = copy.deepcopy(SESSION)
        self.calls = []

    def request(self, method, path, body=None):
        self.calls.append((method, path, body))
        if path == "/lol-gameflow/v1/gameflow-phase":
            return 200, "ChampSelect"
        if path == "/lol-champ-select/v1/session":
            return 200, self.session
        if path.endswith("-champion-ids"):
            return 200, [103, 61, 134, 157]
        if method == "PATCH" and "/actions/" in path:
            self.session["actions"][0][0]["championId"] = body["championId"]
            return 204, None
        if path == "/lol-perks/v1/pages" and method == "GET":
            return 200, []
        if path == "/lol-perks/v1/inventory":
            return 200, {"ownedPageCount": 5}
        return 200, {}


class FakeOpgg:
    def __init__(self):
        self.asked = []

    def build(self, alias, pos):
        self.asked.append((alias, pos))
        return Build([14, 4], [], [], None, [], [], 50.0, 100)


def make_cs(settings):
    lcu = CsLcu()
    op = FakeOpgg()
    acc = AutoAccepter(find=lambda: Credentials(1, "p"), make_client=lambda c: lcu, clock=FakeClock(),
                       settings=settings, opgg=op, run_async=lambda f: f())
    return acc, lcu, op


def test_champ_select_hovers_first_choice():
    acc, lcu, _ = make_cs(Settings())
    acc.tick()
    assert ("PATCH", "/lol-champ-select/v1/session/actions/10", {"championId": 103}) in lcu.calls


def test_runes_and_spells_applied_once_for_shown_champion():
    s = Settings()
    s.runes["103"] = PAGE
    acc, lcu, op = make_cs(s)
    acc.alias_of = {103: "ahri"}.get
    acc.tick()
    acc.tick()
    acc.tick()
    posts = [c for c in lcu.calls if c[:2] == ("POST", "/lol-perks/v1/pages")]
    assert len(posts) == 1 and posts[0][2]["selectedPerkIds"] == PAGE["selectedPerkIds"]
    spells = [c for c in lcu.calls if c[1] == "/lol-champ-select/v1/session/my-selection"]
    assert spells == [("PATCH", "/lol-champ-select/v1/session/my-selection", {"spell1Id": 4, "spell2Id": 14})]
    assert op.asked == [("ahri", "mid")]
    assert acc.snapshot.shown == 103 and acc.snapshot.lane == "middle" and acc.snapshot.their == [122]


def test_runes_and_spells_off():
    s = Settings()
    s.runes["103"] = PAGE
    s.toggles["runes"] = s.toggles["spells"] = False
    acc, lcu, op = make_cs(s)
    acc.alias_of = {103: "ahri"}.get
    acc.tick()
    acc.tick()
    assert not [c for c in lcu.calls if c[0] == "POST" and "perks" in c[1]]
    assert op.asked == []


class FakeOpggRunes(FakeOpgg):
    def rune_pages(self, alias, pos, n=3):
        from opgg import RunePage
        self.asked.append(("runes", alias, pos))
        return [RunePage(8100, 8200, [8112, 8143, 8140, 8135, 8226, 8210, 5008, 5008, 5001], 1000, 51.0)]


def test_no_saved_page_uses_opgg_first_page():
    lcu = CsLcu()
    op = FakeOpggRunes()
    acc = AutoAccepter(find=lambda: Credentials(1, "p"), make_client=lambda c: lcu, clock=FakeClock(),
                       settings=Settings(), opgg=op, run_async=lambda f: f())
    acc.alias_of = {103: "ahri"}.get
    acc.tick()
    acc.tick()
    posts = [c for c in lcu.calls if c[:2] == ("POST", "/lol-perks/v1/pages")]
    assert len(posts) == 1
    assert posts[0][2]["primaryStyleId"] == 8100 and posts[0][2]["selectedPerkIds"][0] == 8112
    assert ("runes", "ahri", "mid") in op.asked


def test_rune_choice_during_champ_select_is_applied_again():
    lcu = CsLcu()
    op = FakeOpggRunes()
    s = Settings()
    acc = AutoAccepter(find=lambda: Credentials(1, "p"), make_client=lambda c: lcu, clock=FakeClock(),
                       settings=s, opgg=op, run_async=lambda f: f())
    acc.alias_of = {103: "ahri"}.get
    acc.tick()
    acc.tick()
    other = {"primaryStyleId": 8200, "subStyleId": 8100, "selectedPerkIds": [8229, 8226, 8210, 8237, 8143, 8135, 5008, 5008, 5001]}
    s.runes["103"] = other  # kullanıcı seçim sırasında Rünler sekmesinde başka sayfa seçti
    acc.tick()
    acc.tick()
    posts = [c[2]["selectedPerkIds"] for c in lcu.calls if c[:2] == ("POST", "/lol-perks/v1/pages")]
    assert posts == [[8112, 8143, 8140, 8135, 8226, 8210, 5008, 5008, 5001], other["selectedPerkIds"]]


def test_in_game_snapshot_has_live_data():
    from livegame import LiveGame, LiveGameError

    lcu = FakeLcu()
    lcu.phase = "InProgress"
    state = {"live": LiveGame(872, "talon", "middle", "ORDER", [3142], 6500, 900, 5, 2)}

    def reader():
        if state["live"] is None:
            raise LiveGameError("yükleniyor")
        return state["live"]

    acc = AutoAccepter(find=lambda: Credentials(1, "p"), make_client=lambda c: lcu, clock=FakeClock(), live_reader=reader)
    assert acc.tick() == "Oyunda"
    assert acc.snapshot.phase == "InProgress" and acc.snapshot.live.gold_diff == 5600
    state["live"] = None
    assert acc.tick() == "Oyunda" and acc.snapshot.live is None
