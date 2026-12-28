"""Metric G2 on hand-made matches; no Docker needed."""

from collections.abc import Callable
from pathlib import Path

import duckdb

from analytics.fire_damage import COLUMNS, fire_damage
from analytics.worker import load_match

WriteMatch = Callable[..., Path]  # the write_match fixture from conftest.py

THROWER, MATE, ENEMY_1, ENEMY_2 = "1", "2", "3", "4"
# Every player's side in round 1 (one ticks row each is enough).
SIDES = [
    (0, 1, THROWER, "T", True),
    (0, 1, MATE, "T", True),
    (0, 1, ENEMY_1, "CT", True),
    (0, 1, ENEMY_2, "CT", True),
]


def compute(match_dir: Path) -> list[dict]:
    con = duckdb.connect()
    load_match(con, match_dir)
    return [dict(zip(COLUMNS, row, strict=True)) for row in fire_damage(con)]


def test_damage_is_split_into_enemies_team_and_self(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "molotov", THROWER, 100, 200, 500)],
        damage=[
            (230, 1, THROWER, ENEMY_1, "inferno", 4),
            (240, 1, THROWER, ENEMY_1, "inferno", 8),  # the same enemy again
            (240, 1, THROWER, ENEMY_2, "inferno", 5),
            (250, 1, THROWER, MATE, "inferno", 2),
            (260, 1, THROWER, THROWER, "inferno", 1),
        ],
        ticks=SIDES,
    )

    assert compute(match_dir) == [
        {
            "grenade_id": 10,
            "round": 1,
            "grenade_type": "molotov",
            "thrower_steamid": THROWER,
            "enemy_health": 17,
            "team_health": 2,
            "self_health": 1,
            "enemies_hit": 2,
            "ignited": True,
            "ambiguous": False,
        }
    ]


def test_only_hits_while_the_fire_burns_count(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "incendiary", THROWER, 100, 200, 500)],
        damage=[
            (199, 1, THROWER, ENEMY_1, "inferno", 1),  # before the fire
            (200, 1, THROWER, ENEMY_1, "inferno", 10),  # first tick
            (500, 1, THROWER, ENEMY_1, "inferno", 20),  # last tick
            (501, 1, THROWER, ENEMY_1, "inferno", 2),  # after the fire
        ],
        ticks=SIDES,
    )

    [row] = compute(match_dir)

    assert row["enemy_health"] == 30


def test_other_weapons_and_throwers_do_not_count(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "molotov", THROWER, 100, 200, 500)],
        damage=[
            (150, 1, THROWER, ENEMY_1, "molotov", 2),  # hit by the flying grenade
            (300, 1, THROWER, ENEMY_1, "ak47", 27),
            (300, 1, MATE, ENEMY_1, "inferno", 8),
        ],
        ticks=SIDES,
    )

    [row] = compute(match_dir)

    assert (row["enemy_health"], row["enemies_hit"]) == (0, 0)


def test_grenade_that_never_ignited_has_zero_damage_and_a_flag(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "molotov", THROWER, 100, None, None)],
        ticks=SIDES,
    )

    [row] = compute(match_dir)

    assert (row["enemy_health"], row["ignited"], row["ambiguous"]) == (0, False, False)


def test_hit_in_two_fires_at_once_counts_once_for_the_earlier(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[
            (10, 1, "molotov", THROWER, 100, 200, 500),
            (11, 1, "molotov", THROWER, 300, 400, 700),
            (12, 1, "molotov", THROWER, 800, 900, 1200),  # burns alone
        ],
        damage=[
            (450, 1, THROWER, ENEMY_1, "inferno", 8),  # both 10 and 11 burn
            (
                450,
                1,
                THROWER,
                ENEMY_2,
                "inferno",
                8,
            ),  # an equal hit in the same tick is another hit
            (600, 1, THROWER, ENEMY_1, "inferno", 5),  # only 11 burns
        ],
        ticks=SIDES,
    )

    rows = compute(match_dir)

    assert [(r["grenade_id"], r["enemy_health"], r["ambiguous"]) for r in rows] == [
        (10, 16, True),
        (11, 5, True),
        (12, 0, False),
    ]


def test_other_grenade_types_are_ignored(write_match: WriteMatch) -> None:
    match_dir = write_match(grenades=[(10, 1, "he", THROWER, 100, 200, None)], ticks=SIDES)

    assert compute(match_dir) == []
