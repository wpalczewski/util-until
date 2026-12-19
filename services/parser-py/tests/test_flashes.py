"""Unit tests for flash_blinds on hand-made frames shaped like demoparser2 output."""

import polars as pl

from parser_py.flashes import build_flash_blinds


def props(rows: list[tuple[int, int, float]]) -> pl.DataFrame:
    """rows: (tick, steamid, flash_duration)."""
    return pl.DataFrame(
        rows,
        schema={"tick": pl.Int32, "steamid": pl.UInt64, "flash_duration": pl.Float32},
        orient="row",
    )


def test_blind_is_a_change_of_flash_duration_on_the_detonation_tick() -> None:
    flashes = pl.DataFrame(
        {"grenade_id": [7], "detonate_tick": [100]},
        schema={"grenade_id": pl.UInt32, "detonate_tick": pl.Int32},
    )
    raw = props(
        [
            (99, 1, 0.0),
            (100, 1, 2.5),  # newly blinded
            (99, 2, 3.0),
            (100, 2, 1.5),  # blinded again, the new value is lower
            (99, 3, 4.0),
            (100, 3, 4.0),  # unchanged: an older blind, not this flash
        ]
    )

    blinds = build_flash_blinds(flashes, raw)

    assert blinds.rows() == [(7, 100, "1", 2.5), (7, 100, "2", 1.5)]


def test_two_flashes_on_one_tick_leave_grenade_id_empty() -> None:
    flashes = pl.DataFrame(
        {"grenade_id": [7, 8], "detonate_tick": [100, 100]},
        schema={"grenade_id": pl.UInt32, "detonate_tick": pl.Int32},
    )

    blinds = build_flash_blinds(flashes, props([(99, 1, 0.0), (100, 1, 2.5)]))

    assert blinds.select("grenade_id", "steamid").rows() == [(None, "1")]
