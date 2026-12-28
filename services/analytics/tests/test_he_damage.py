"""Metric G1 on hand-made matches; no Docker needed."""

from collections.abc import Callable
from pathlib import Path

import duckdb
import pytest

from analytics.he_damage import COLUMNS, he_damage
from analytics.worker import UnsupportedSchemaError, load_match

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
    return [dict(zip(COLUMNS, row, strict=True)) for row in he_damage(con)]


def test_damage_is_split_into_enemies_team_and_self(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "he", THROWER, 100, 200, None)],
        damage=[
            (200, 1, THROWER, ENEMY_1, "hegrenade", 40),
            (200, 1, THROWER, ENEMY_2, "hegrenade", 25),
            (200, 1, THROWER, MATE, "hegrenade", 7),
            (200, 1, THROWER, THROWER, "hegrenade", 3),
        ],
        ticks=SIDES,
    )

    assert compute(match_dir) == [
        {
            "grenade_id": 10,
            "round": 1,
            "thrower_steamid": THROWER,
            "enemy_health": 65,
            "team_health": 7,
            "self_health": 3,
            "enemies_hit": 2,
            "ambiguous": False,
        }
    ]


def test_only_explosion_damage_of_the_thrower_counts(write_match: WriteMatch) -> None:
    match_dir = write_match(
        grenades=[(10, 1, "he", THROWER, 100, 200, None)],
        damage=[
            (150, 1, THROWER, ENEMY_1, "hegrenade", 2),  # hit while the grenade flies
            (200, 1, THROWER, ENEMY_1, "ak47", 27),  # same tick, another weapon
            (200, 1, MATE, ENEMY_2, "hegrenade", 30),  # same tick, another thrower's HE
        ],
        ticks=SIDES,
    )

    [row] = compute(match_dir)

    assert (row["enemy_health"], row["enemies_hit"]) == (0, 0)


def test_he_without_hits_has_zero_damage(write_match: WriteMatch) -> None:
    match_dir = write_match(grenades=[(10, 1, "he", THROWER, 100, 200, None)], ticks=SIDES)

    [row] = compute(match_dir)

    assert (row["enemy_health"], row["team_health"], row["self_health"]) == (0, 0, 0)


def test_other_grenade_types_are_ignored(write_match: WriteMatch) -> None:
    match_dir = write_match(grenades=[(10, 1, "flash", THROWER, 100, 200, None)], ticks=SIDES)

    assert compute(match_dir) == []


def test_two_hes_in_one_tick_give_the_damage_to_the_first_and_are_flagged(
    write_match: WriteMatch,
) -> None:
    match_dir = write_match(
        grenades=[(11, 1, "he", THROWER, 120, 200, None), (10, 1, "he", THROWER, 100, 200, None)],
        damage=[(200, 1, THROWER, ENEMY_1, "hegrenade", 50)],
        ticks=SIDES,
    )

    rows = compute(match_dir)

    assert [(r["grenade_id"], r["enemy_health"], r["ambiguous"]) for r in rows] == [
        (10, 50, True),  # thrown first
        (11, 0, True),
    ]


def test_files_of_another_contract_version_are_rejected(write_match: WriteMatch) -> None:
    match_dir = write_match(schema_version="1")

    with pytest.raises(UnsupportedSchemaError, match="schema_version '1', expected '2'"):
        compute(match_dir)
