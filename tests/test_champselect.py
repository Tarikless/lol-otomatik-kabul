from champselect import Action, Planner, duo_partner, enemy_laner, my_lane
from settings import Settings

ME = 2


def session(my_pick=None, my_ban=None, others=(), their=(), bans=(), lane="middle", time_left=25000, allies=()):
    """my_pick/my_ban: dict(championId, isInProgress, completed); others: diğer eylemler."""
    actions = []
    if my_ban is not None:
        actions.append([{**dict(id=1, actorCellId=ME, type="ban", championId=0, completed=False, isInProgress=False, isAllyAction=True), **my_ban}])
    if my_pick is not None:
        actions.append([{**dict(id=10, actorCellId=ME, type="pick", championId=0, completed=False, isInProgress=False, isAllyAction=True), **my_pick}])
    actions.append([{**dict(isAllyAction=True, completed=False, isInProgress=False), **o} for o in others])
    my_team = [dict(cellId=ME, assignedPosition=lane, championId=0, championPickIntent=0)]
    my_team += [dict(cellId=c, assignedPosition=p, championId=ch, championPickIntent=intent) for c, p, ch, intent in allies]
    return {
        "localPlayerCellId": ME,
        "myTeam": my_team,
        "theirTeam": [dict(cellId=5 + i, championId=c, assignedPosition="") for i, c in enumerate(their)],
        "actions": actions,
        "bans": {"myTeamBans": list(bans), "theirTeamBans": []},
        "timer": {"phase": "BAN_PICK", "adjustedTimeLeftInPhase": time_left},
    }


AHRI, ORI, SYNDRA = 103, 61, 134
ALL = {AHRI, ORI, SYNDRA, 157, 777, 11, 222}


def st():
    return Settings()  # orta: Ahri, Orianna, Syndra; ban: Yasuo, Yone, Master Yi


def test_hovers_first_choice_immediately():
    p = Planner()
    acts = p.step(session(my_pick={}), st(), ALL, ALL, now=0)
    assert acts == [Action("hover", 10, AHRI)]
    assert p.status[0] == "cs_showing"


def test_banned_first_choice_moves_to_second():
    acts = Planner().step(session(my_pick={}, bans=[AHRI]), st(), ALL, ALL, now=0)
    assert acts == [Action("hover", 10, ORI)]


def test_teammate_hover_is_skipped():
    s = session(my_pick={}, allies=[(1, "top", 0, AHRI)])
    assert Planner().step(s, st(), ALL, ALL, now=0) == [Action("hover", 10, ORI)]


def test_not_owned_is_skipped():
    assert Planner().step(session(my_pick={}), st(), {ORI, SYNDRA}, ALL, now=0) == [Action("hover", 10, ORI)]


def test_switches_when_hovered_champion_gets_taken():
    p = Planner()
    p.step(session(my_pick={}), st(), ALL, ALL, now=0)
    acts = p.step(session(my_pick={"championId": AHRI}, their=[AHRI]), st(), ALL, ALL, now=1)
    assert acts == [Action("hover", 10, ORI)]


def test_waits_for_end_of_timer_then_locks():
    p = Planner()
    p.step(session(my_pick={}), st(), ALL, ALL, now=0)
    assert p.step(session(my_pick={"championId": AHRI, "isInProgress": True}, time_left=20000), st(), ALL, ALL, now=1) == []
    assert p.status[0] == "cs_waiting_lock"
    acts = p.step(session(my_pick={"championId": AHRI, "isInProgress": True}, time_left=1900), st(), ALL, ALL, now=2)
    assert acts == [Action("lock", 10, AHRI)]


def test_manual_hover_is_respected_but_still_locked_at_end():
    p = Planner()
    p.step(session(my_pick={}), st(), ALL, ALL, now=0)
    assert p.step(session(my_pick={"championId": 222}), st(), ALL, ALL, now=1) == []
    assert p.status[0] == "cs_manual"
    acts = p.step(session(my_pick={"championId": 222, "isInProgress": True}, time_left=1500), st(), ALL, ALL, now=2)
    assert acts == [Action("lock", 10, 222)]


def test_no_option_left_does_not_lock():
    p = Planner()
    s = session(my_pick={"isInProgress": True}, bans=[AHRI, ORI, SYNDRA], time_left=1000)
    assert p.step(s, st(), ALL, ALL, now=0) == []
    assert p.status[0] == "cs_no_option"


def test_pick_toggle_off_does_nothing():
    s = st()
    s.toggles["pick"] = False
    assert Planner().step(session(my_pick={"isInProgress": True}, time_left=1000), s, ALL, ALL, now=0) == []


def test_ban_waits_two_seconds_and_skips_teammate_hover():
    p = Planner()
    sess = session(my_ban={"isInProgress": True}, allies=[(1, "top", 0, 157)])
    assert p.step(sess, st(), ALL, ALL, now=10) == []
    assert p.status == ("cs_ban_in", {"champ": 777, "n": 2})
    assert p.step(sess, st(), ALL, ALL, now=12.1) == [Action("ban_hover", 1, 777), Action("ban_lock", 1, 777)]
    assert p.step(sess, st(), ALL, ALL, now=12.6) == []


def test_manual_ban_is_respected():
    p = Planner()
    p.step(session(my_ban={"isInProgress": True}), st(), ALL, ALL, now=0)
    assert p.step(session(my_ban={"isInProgress": True, "championId": 222}), st(), ALL, ALL, now=3) == []


def test_force_show_from_app():
    p = Planner()
    p.step(session(my_pick={}), st(), ALL, ALL, now=0)
    p.manual(SYNDRA)
    assert p.step(session(my_pick={"championId": AHRI}), st(), ALL, ALL, now=1) == [Action("hover", 10, SYNDRA)]
    assert p.step(session(my_pick={"championId": SYNDRA}, bans=[]), st(), ALL, ALL, now=2) == []
    assert p.shown_champion == SYNDRA


def test_lane_helpers():
    s = session(my_pick={}, lane="", allies=[(1, "jungle", 64, 0)])
    assert my_lane(s, st()) == "middle"  # rol yok -> fallback
    s2 = session(my_pick={}, lane="bottom", allies=[(3, "utility", 0, 412)], their=[122, 222])
    assert duo_partner(s2, "bottom") == 412
    main = {122: "top", 222: "bottom"}.get
    assert enemy_laner(s2, "bottom", main) == 222
    assert enemy_laner(s2, "middle", main) is None


def test_lock_uses_elapsed_time_since_timer_snapshot():
    """İstemci kalan süreyi internalNowInEpochMs anındaki anlık görüntü olarak verir; geçen süre düşülmeli."""
    p = Planner()
    s0 = session(my_pick={"isInProgress": True}, time_left=25000)
    s0["timer"]["internalNowInEpochMs"] = 1_000_000
    assert p.step(s0, st(), ALL, ALL, now=0, epoch_ms=1_000_000) == [Action("hover", 10, AHRI)]
    s = session(my_pick={"championId": AHRI, "isInProgress": True}, time_left=25000)
    s["timer"]["internalNowInEpochMs"] = 1_000_000
    assert p.step(s, st(), ALL, ALL, now=1, epoch_ms=1_010_000) == []      # 15 sn kaldı
    assert p.status == ("cs_waiting_lock", {"champ": AHRI, "n": 15})
    assert p.step(s, st(), ALL, ALL, now=2, epoch_ms=1_023_500) == [Action("lock", 10, AHRI)]  # 1,5 sn kaldı


def ban_session(phase, **kw):
    s = session(my_ban={"isInProgress": True, **kw})
    s["timer"]["phase"] = phase
    return s


def test_no_ban_during_planning_phase():
    """Gerçek istemci günlüğü: PLANNING'de ban eylemi 'sırada' görünür ama ban işlenmez."""
    p = Planner()
    assert p.step(ban_session("PLANNING"), st(), ALL, ALL, now=0) == []
    assert p.step(ban_session("PLANNING"), st(), ALL, ALL, now=5) == []
    # Ban aşaması başlayınca 2 sn sayılır
    assert p.step(ban_session("BAN_PICK"), st(), ALL, ALL, now=12) == []
    assert p.step(ban_session("BAN_PICK"), st(), ALL, ALL, now=14.1) == [Action("ban_hover", 1, 157), Action("ban_lock", 1, 157)]


def test_ban_is_sent_again_if_still_not_completed():
    p = Planner()
    p.step(ban_session("BAN_PICK"), st(), ALL, ALL, now=0)
    assert p.step(ban_session("BAN_PICK"), st(), ALL, ALL, now=2.1) == [Action("ban_hover", 1, 157), Action("ban_lock", 1, 157)]
    still = ban_session("BAN_PICK", championId=157)  # istemci hâlâ tamamlanmamış diyor
    assert p.step(still, st(), ALL, ALL, now=3.0) == []
    assert p.step(still, st(), ALL, ALL, now=4.2) == [Action("ban_lock", 1, 157)]


def test_lock_is_sent_again_if_still_not_completed():
    p = Planner()
    p.step(session(my_pick={}), st(), ALL, ALL, now=0)
    s = session(my_pick={"championId": AHRI, "isInProgress": True}, time_left=1500)
    assert p.step(s, st(), ALL, ALL, now=1) == [Action("lock", 10, AHRI)]
    assert p.step(s, st(), ALL, ALL, now=1.5) == []
    assert p.step(s, st(), ALL, ALL, now=3.1) == [Action("lock", 10, AHRI)]


def test_ban_ignores_suspiciously_small_bannable_list():
    """Gerçek istemci günlüğü: ban aşamasında bannable-champion-ids tek elemanlı geliyor."""
    p = Planner()
    p.step(ban_session("BAN_PICK"), st(), ALL, {999}, now=0)
    assert p.step(ban_session("BAN_PICK"), st(), ALL, {999}, now=2.1) == [Action("ban_hover", 1, 157), Action("ban_lock", 1, 157)]


def test_ban_respects_a_real_bannable_list():
    p = Planner()
    big = set(range(1000, 1100)) | {777}  # Yasuo banlanamaz, Yone banlanabilir
    p.step(ban_session("BAN_PICK"), st(), ALL, big, now=0)
    assert p.step(ban_session("BAN_PICK"), st(), ALL, big, now=2.1) == [Action("ban_hover", 1, 777), Action("ban_lock", 1, 777)]
