"""Unit tests for players and ticks on hand-made frames shaped like demoparser2 output."""

import polars as pl

from parser_py.players import build_players, build_ticks, sample_ticks

ROUNDS = pl.DataFrame(
    {"round": [1, 2], "start_tick": [100, 400]},
    schema_overrides={"round": pl.Int32, "start_tick": pl.Int32},
)


def raw_ticks(rows: list[tuple[int, int, str, str, str]]) -> pl.DataFrame:
    """rows: (tick, steamid, name, team_name, team_clan_name)."""
    df = pl.DataFrame(
        rows,
        schema={
            "tick": pl.Int32,
            "steamid": pl.UInt64,
            "name": pl.String,
            "team_name": pl.String,
            "team_clan_name": pl.String,
        },
        orient="row",
    )
    return df.with_columns(
        X=pl.lit(1.0),
        Y=pl.lit(2.0),
        Z=pl.lit(3.0),
        yaw=pl.lit(90.0),
        is_alive=pl.lit(True),
        health=pl.lit(100, pl.Int32),
        last_place_name=pl.lit("CTSpawn"),
    )


def test_sample_ticks_are_multiples_of_eight() -> None:
    assert sample_ticks(3, 30) == [8, 16, 24]


def test_ticks_before_round_one_are_dropped_and_sides_mapped() -> None:
    raw = raw_ticks(
        [
            (96, 1, "a", "CT", "Alpha"),
            (104, 1, "a", "CT", "Alpha"),
            (408, 1, "a", "TERRORIST", "Alpha"),
        ]
    )

    ticks = build_ticks(raw, ROUNDS)

    assert ticks.select("tick", "round", "steamid", "side").rows() == [
        (104, 1, "1", "CT"),
        (408, 2, "1", "T"),
    ]
    assert ticks["place"].to_list() == ["CTSpawn", "CTSpawn"]


def test_players_use_their_first_tick_inside_a_round() -> None:
    raw = raw_ticks(
        [
            (96, 1, "old_name", "TERRORIST", "Alpha"),
            (104, 1, "a", "CT", "Alpha"),
            (104, 2, "b", "TERRORIST", "Beta"),
        ]
    )

    players = build_players(raw, build_ticks(raw, ROUNDS))

    assert players.rows() == [("1", "a", "Alpha", "CT"), ("2", "b", "Beta", "T")]
