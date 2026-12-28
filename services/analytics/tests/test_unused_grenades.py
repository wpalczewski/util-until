"""Metric G4 on hand-made matches; no Docker needed."""

from collections.abc import Callable
from pathlib import Path

import duckdb

from analytics.unused_grenades import COLUMNS, unused_grenades
from analytics.worker import load_match

WriteMatch = Callable[..., Path]  # the write_match fixture from conftest.py

VICTIM, OTHER = "1", "2"
SIDES = [(0, 1, VICTIM, "T", True), (0, 1, OTHER, "CT", True)]
ROUND = (1, 0, 100, 1000)  # round, start, freeze end, end


def death(
    tick: int,
    victim: str | None = VICTIM,
    weapon: str = "ak47",
    grenades: tuple[int | None, ...] = (1, 0, 0, 0, 0),
) -> tuple:
    """A kill event; grenades = smokes, flashes, HEs, molotovs, incendiaries of the victim."""
    return (tick, 1, "kill", victim, None, False, weapon, *grenades)


def compute(match_dir: Path) -> list[dict]:
    con = duckdb.connect()
    load_match(con, match_dir)
    return [dict(zip(COLUMNS, row, strict=True)) for row in unused_grenades(con)]


def test_every_grenade_type_has_its_count(write_match: WriteMatch) -> None:
    match_dir = write_match(
        events=[death(500, grenades=(1, 2, 3, 4, 5))], rounds=[ROUND], ticks=SIDES
    )

    assert compute(match_dir) == [
        {
            "round": 1,
            "victim_steamid": VICTIM,
            "side": "T",
            "tick": 500,
            "smokes": 1,
            "flashes": 2,
            "hes": 3,
            "molotovs": 4,
            "incendiaries": 5,
        }
    ]


def test_death_without_grenades_is_a_row_with_zeros(write_match: WriteMatch) -> None:
    # Needed for averages: "0 grenades lost" is a result too.
    match_dir = write_match(
        events=[death(500, grenades=(0, 0, 0, 0, 0))], rounds=[ROUND], ticks=SIDES
    )

    [row] = compute(match_dir)

    assert row["smokes"] == 0


def test_deaths_before_the_freeze_end_do_not_count(write_match: WriteMatch) -> None:
    match_dir = write_match(
        events=[
            death(50, weapon="world"),
            death(60, victim=None, weapon="world", grenades=(None,) * 5),
            death(500),  # the same player dies in play: this one counts
        ],
        rounds=[ROUND],
        ticks=SIDES,
    )

    assert [row["tick"] for row in compute(match_dir)] == [500]


def test_after_the_round_end_only_world_deaths_are_left_out(write_match: WriteMatch) -> None:
    match_dir = write_match(
        events=[
            death(1100, victim=VICTIM, weapon="world"),
            death(1100, victim=OTHER, weapon="planted_c4"),
        ],
        rounds=[ROUND],
        ticks=SIDES,
    )

    assert [row["victim_steamid"] for row in compute(match_dir)] == [OTHER]


def test_world_death_during_the_round_counts(write_match: WriteMatch) -> None:
    match_dir = write_match(events=[death(500, weapon="world")], rounds=[ROUND], ticks=SIDES)

    assert len(compute(match_dir)) == 1


def test_only_the_first_death_in_a_round_counts(write_match: WriteMatch) -> None:
    match_dir = write_match(
        events=[death(700, grenades=(0, 0, 0, 0, 0)), death(500)], rounds=[ROUND], ticks=SIDES
    )

    assert [(row["tick"], row["smokes"]) for row in compute(match_dir)] == [(500, 1)]


def test_round_without_a_freeze_end_keeps_its_deaths(write_match: WriteMatch) -> None:
    match_dir = write_match(events=[death(500)], rounds=[(1, 0, None, 1000)], ticks=SIDES)

    assert len(compute(match_dir)) == 1


def test_bomb_events_are_not_deaths(write_match: WriteMatch) -> None:
    match_dir = write_match(events=[(500, 1, "bomb_planted")], rounds=[ROUND], ticks=SIDES)

    assert compute(match_dir) == []


def test_kill_without_a_known_victim_is_left_out(write_match: WriteMatch) -> None:
    match_dir = write_match(
        events=[death(500, victim=None, grenades=(None,) * 5)], rounds=[ROUND], ticks=SIDES
    )

    assert compute(match_dir) == []
