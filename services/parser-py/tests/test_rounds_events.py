"""Unit tests for rounds and events on hand-made frames shaped like demoparser2 output."""

import polars as pl

from parser_py.events import build_bomb_events, build_kills, count_victim_grenades
from parser_py.rounds import assign_round, build_rounds


def make_rounds() -> pl.DataFrame:
    return build_rounds(
        match_start_tick=50,
        round_starts=pl.DataFrame({"tick": [0, 100, 400]}),
        freeze_ends=pl.DataFrame({"tick": [150, 450]}),
        round_ends=pl.DataFrame(
            {
                "tick": [0, 300, 700],
                "winner": [None, "T", "CT"],
                "reason": [None, "ct_killed", "bomb_defused"],
            }
        ),
        officially_ended=pl.DataFrame({"tick": [390]}),
    )


def test_rounds_before_match_start_are_dropped_and_numbered_by_tick() -> None:
    # FACEIT: a pre-match round ends at 300, the match goes live at 350 (begin_new_match).
    # round_end's own round numbers are one too high there, so the parser does not read them.
    rounds = build_rounds(
        match_start_tick=350,
        round_starts=pl.DataFrame({"tick": [1, 349, 900]}),
        freeze_ends=pl.DataFrame({"tick": [100, 450, 950]}),
        round_ends=pl.DataFrame(
            {
                "tick": [0, 300, 800, 1200],
                "winner": [None, "T", "CT", "T"],
                "reason": [None, "ct_killed", "t_killed", "ct_killed"],
            }
        ),
        officially_ended=pl.DataFrame({"tick": [320, 850]}),
    )

    assert rounds.select("round", "start_tick", "freeze_end_tick", "end_tick").rows() == [
        (1, 349, 450, 800),
        (2, 900, 950, 1200),
    ]


def test_rounds_drop_fake_round_zero_and_use_last_start() -> None:
    rounds = make_rounds()

    assert rounds.select("round", "start_tick", "end_tick", "winner").rows() == [
        (1, 100, 300, "T"),
        (2, 400, 700, "CT"),
    ]


def test_rounds_freeze_and_official_end_are_matched_per_round() -> None:
    rounds = make_rounds()

    assert rounds["freeze_end_tick"].to_list() == [150, 450]
    assert rounds["official_end_tick"].to_list() == [390, None]


def test_tick_after_round_end_still_belongs_to_that_round() -> None:
    ticks = pl.DataFrame({"tick": [50, 120, 350, 800]})

    result = assign_round(ticks, "tick", make_rounds())

    assert result["round"].to_list() == [None, 1, 1, 2]


def test_kill_maps_attacker_to_actor_and_user_to_victim() -> None:
    deaths = pl.DataFrame(
        {
            "tick": [10],
            "attacker_steamid": ["1"],
            "attacker_name": ["a"],
            "attacker_X": [1.0],
            "attacker_Y": [2.0],
            "attacker_Z": [3.0],
            "user_steamid": ["2"],
            "user_name": ["b"],
            "user_X": [4.0],
            "user_Y": [5.0],
            "user_Z": [6.0],
            "assister_steamid": [None],
            "weapon": ["ak47"],
            "headshot": [True],
            "thrusmoke": [False],
            "attackerblind": [False],
            "assistedflash": [False],
        }
    )

    row = build_kills(deaths).row(0, named=True)

    assert row["event_type"] == "kill"
    assert (row["actor_steamid"], row["actor_x"]) == ("1", 1.0)
    assert (row["victim_steamid"], row["victim_z"]) == ("2", 6.0)


def test_bomb_events_keep_their_type_and_site() -> None:
    planted = pl.DataFrame(
        {
            "tick": [5],
            "site": [407],
            "user_steamid": ["1"],
            "user_name": ["a"],
            "user_X": [0.0],
            "user_Y": [0.0],
            "user_Z": [0.0],
        }
    )

    result = build_bomb_events({"bomb_planted": planted, "bomb_defused": planted.clear()})

    assert result.select("event_type", "bomb_site_id").rows() == [("bomb_planted", 407)]


def test_victim_grenades_are_counted_one_tick_before_death() -> None:
    kills = pl.DataFrame({"tick": [500, 900], "victim_steamid": ["1", "2"]})
    inventory = pl.DataFrame(
        {
            "tick": [499, 899],
            "steamid": [1, 2],
            "inventory": [
                ["Knife", "AK-47", "Flashbang", "Flashbang", "Molotov"],
                ["Knife", "Glock-18"],
            ],
        },
        schema_overrides={"steamid": pl.UInt64},
    )

    result = count_victim_grenades(kills, inventory).sort("tick")

    first, second = result.rows(named=True)
    assert (first["victim_flashes"], first["victim_molotovs"], first["victim_smokes"]) == (2, 1, 0)
    assert second["victim_flashes"] == 0
