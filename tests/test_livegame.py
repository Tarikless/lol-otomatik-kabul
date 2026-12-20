from livegame import LIVE_URL, LiveGameError, parse, read

ITEM_COST = {1036: 350, 3142: 2800, 1055: 450, 2003: 50, 3340: 0, 6692: 3000, 1001: 300}


def player(name, champ, team, pos, items, kills=0):
    return {"riotId": name, "summonerName": name, "championName": champ,
            "rawChampionName": f"game_character_displayname_{champ}", "team": team, "position": pos,
            "scores": {"kills": kills, "deaths": 0, "assists": 0, "creepScore": 0, "wardScore": 0},
            "items": [{"itemID": i, "count": c, "price": 1} for i, c in items]}


DATA = {
    "activePlayer": {"riotId": "Ben#TR1", "currentGold": 812.5},
    "allPlayers": [
        player("Ben#TR1", "Talon", "ORDER", "MIDDLE", [(1036, 2), (3142, 1), (3340, 1)], kills=4),
        player("Dost#TR1", "LeeSin", "ORDER", "JUNGLE", [(6692, 1)], kills=1),
        player("Rakip#TR1", "Zed", "CHAOS", "MIDDLE", [(1055, 1), (2003, 3)], kills=2),
        player("Rakip2#TR1", "MonkeyKing", "CHAOS", "TOP", [(1001, 1)]),
    ],
    "gameData": {"gameMode": "CLASSIC", "gameTime": 872.6},
}


def test_parse_time_score_and_me():
    g = parse(DATA, ITEM_COST.get)
    assert g.seconds == 872
    assert (g.my_alias, g.my_position, g.my_team) == ("talon", "middle", "ORDER")
    assert (g.my_kills_team, g.enemy_kills_team) == (5, 2)
    assert g.my_items == [1036, 1036, 3142, 3340]


def test_gold_is_item_value_difference():
    g = parse(DATA, ITEM_COST.get)
    # benim takım: 2*350 + 2800 + 0 + 3000 = 6500 ; rakip: 450 + 3*50 + 300 = 900
    assert (g.my_gold, g.enemy_gold, g.gold_diff) == (6500, 900, 5600)


def test_unknown_items_and_positions_are_tolerated():
    data = {"activePlayer": {"riotId": "X"}, "allPlayers": [player("X", "Ahri", "CHAOS", "", [(999999, 1)])],
            "gameData": {"gameTime": 5}}
    g = parse(data, ITEM_COST.get)
    assert g.my_position is None and g.my_gold == 0 and g.my_team == "CHAOS"


def test_read_wraps_errors():
    def down(url):
        raise OSError("oyun yok")
    try:
        read(down, ITEM_COST.get)
    except LiveGameError:
        pass
    else:
        raise AssertionError("LiveGameError bekleniyordu")
    seen = []
    assert read(lambda url: seen.append(url) or DATA, ITEM_COST.get).seconds == 872
    assert seen == [LIVE_URL]
