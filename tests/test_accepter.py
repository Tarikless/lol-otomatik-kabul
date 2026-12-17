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
