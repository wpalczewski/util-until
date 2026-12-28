"""Metric G3 on hand-made matches; no Docker needed."""

from collections.abc import Callable
from pathlib import Path

import duckdb

from analytics.flash_effects import COLUMNS, flash_effects
from analytics.worker import load_match

WriteMatch = Callable[..., Path]  # the write_match fixture from conftest.py

THROWER, MATE, ENEMY_1, ENEMY_2 = "1", "2", "3", "4"
# Every player alive in round 1 (the last row before a flash counts, so one each is enough).
ALIVE = [
    (0, 1, THROWER, "T", True),
    (0, 1, MATE, "T", True),
    (0, 1, ENEMY_1, "CT", True),
    (0, 1, ENEMY_2, "CT", True),
]


def compute(match_dir: Path) -> list[dict]:
    con = duckdb.connect()
    load_match(con, match_dir)
    return [dict(zip(COLUMNS, row, strict=True)) for row in flash_effects(con)]


def test_blinds_are_split_into_enemies_team_and_self(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "flash", THROWER, 100, 200, None)],
        flash_blinds=[
            (10, 200, 1, ENEMY_1, 2.5),
            (10, 200, 1, ENEMY_2, 1.0),
            (10, 200, 1, MATE, 4.0),
            (10, 200, 1, THROWER, 0.5),
        ],
        ticks=ALIVE,
    )

    assert compute(match_dir) == [
        {
            "grenade_id": 10,
            "round": 1,
            "thrower_steamid": THROWER,
            "enemies_blinded": 2,
            "enemy_duration_sum": 3.5,
            "enemy_duration_max": 2.5,
            "teammates_blinded": 1,
            "self_blinded": True,
            "assisted_kills": 0,
            "ambiguous": False,
        }
    ]


def test_flash_that_blinded_nobody_has_zeros(write_match: WriteMatch) -> None:
    match_dir = write_match(grenades=[(10, 1, "flash", THROWER, 100, 200, None)], ticks=ALIVE)

    [row] = compute(match_dir)

    assert (row["enemies_blinded"], row["teammates_blinded"], row["self_blinded"]) == (0, 0, False)
    assert (row["enemy_duration_sum"], row["enemy_duration_max"]) == (0, 0)


def test_dead_players_do_not_count(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "flash", THROWER, 100, 200, None)],
        flash_blinds=[(10, 200, 1, ENEMY_1, 2.0), (10, 200, 1, ENEMY_2, 3.0)],
        ticks=[
            *ALIVE,
            (192, 1, ENEMY_1, "CT", False),  # died before the flash
            (208, 1, ENEMY_2, "CT", False),  # died after it
        ],
    )

    [row] = compute(match_dir)

    assert (row["enemies_blinded"], row["enemy_duration_sum"]) == (1, 3.0)


def test_two_flashes_in_one_tick_are_unknown_not_zero(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[
            (10, 1, "flash", THROWER, 100, 200, None),
            (11, 1, "flash", MATE, 110, 200, None),
        ],
        flash_blinds=[(None, 200, 1, ENEMY_1, 2.0)],  # the parser cannot tell which flash
        ticks=ALIVE,
    )

    rows = compute(match_dir)

    assert [(r["grenade_id"], r["enemies_blinded"], r["ambiguous"]) for r in rows] == [
        (10, None, True),
        (11, None, True),
    ]


def test_assist_goes_to_the_last_flash_of_the_assister(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[
            (10, 1, "flash", THROWER, 100, 200, None),
            (11, 1, "flash", THROWER, 210, 300, None),
            (12, 1, "flash", MATE, 220, 320, None),
            (13, 1, "flash", THROWER, 400, 500, None),
        ],
        flash_blinds=[
            (10, 200, 1, ENEMY_1, 2.0),
            (11, 300, 1, ENEMY_1, 2.0),
            (11, 300, 1, ENEMY_2, 2.0),
            (12, 320, 1, ENEMY_1, 2.0),  # later, but another thrower
            (13, 500, 1, ENEMY_1, 2.0),  # after the kills
        ],
        events=[
            (350, 1, "kill", ENEMY_1, THROWER, True),
            (360, 1, "kill", ENEMY_2, THROWER, True),
        ],
        ticks=ALIVE,
    )

    rows = compute(match_dir)

    assert [(r["grenade_id"], r["assisted_kills"]) for r in rows] == [
        (10, 0),
        (11, 2),
        (12, 0),
        (13, 0),
    ]


def test_ordinary_assist_is_not_a_flash_assist(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "flash", THROWER, 100, 200, None)],
        flash_blinds=[(10, 200, 1, ENEMY_1, 2.0)],
        events=[(250, 1, "kill", ENEMY_1, THROWER, False)],
        ticks=ALIVE,
    )

    [row] = compute(match_dir)

    assert row["assisted_kills"] == 0


def test_player_killed_twice_in_a_round_gives_two_assists(write_match: WriteMatch) -> None:
    # Happens in our FACEIT demos, so (round, victim) does not identify a kill.
    match_dir = write_match(
        grenades=[(10, 1, "flash", THROWER, 100, 200, None)],
        flash_blinds=[(10, 200, 1, ENEMY_1, 2.0)],
        events=[
            (250, 1, "kill", ENEMY_1, THROWER, True),
            (290, 1, "kill", ENEMY_1, THROWER, True),
        ],
        ticks=ALIVE,
    )

    [row] = compute(match_dir)

    assert row["assisted_kills"] == 2
