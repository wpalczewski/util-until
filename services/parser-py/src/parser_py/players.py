"""Players and their state sampled every 8th tick (players and ticks contracts)."""

import polars as pl
from demoparser2 import DemoParser

from parser_py.rounds import assign_round

TICK_STEP = 8
# Raw team_name prop -> side. Anything else (e.g. spectators) becomes null.
SIDES = {"TERRORIST": "T", "CT": "CT"}
TICK_PROPS = [
    "X",
    "Y",
    "Z",
    "yaw",
    "team_name",
    "team_clan_name",
    "is_alive",
    "health",
    "last_place_name",
]


def sample_ticks(first_tick: int, last_tick: int, step: int = TICK_STEP) -> list[int]:
    """Multiples of step between first_tick and last_tick (inclusive)."""
    start = -(-first_tick // step) * step  # round up to a multiple of step
    return list(range(start, last_tick + 1, step))


def build_ticks(raw: pl.DataFrame, rounds: pl.DataFrame) -> pl.DataFrame:
    """raw: parse_ticks(TICK_PROPS) rows. Keeps only ticks inside a round (from round 1 on)."""
    return (
        assign_round(raw, "tick", rounds)
        .drop_nulls("round")
        .select(
            pl.col("tick"),
            pl.col("round"),
            pl.col("steamid").cast(pl.String),
            pl.col("X").alias("x"),
            pl.col("Y").alias("y"),
            pl.col("Z").alias("z"),
            pl.col("yaw"),
            pl.col("team_name").replace_strict(SIDES, default=None).alias("side"),
            pl.col("is_alive"),
            pl.col("health"),
            pl.col("last_place_name").alias("place"),
        )
        .sort("tick", "steamid")
    )


def build_players(raw: pl.DataFrame, ticks: pl.DataFrame) -> pl.DataFrame:
    """One row per player in ticks, described by their first sampled tick."""
    first = (
        raw.with_columns(pl.col("steamid").cast(pl.String))
        .join(ticks.select("tick", "steamid"), on=["tick", "steamid"])
        .sort("tick")
        .group_by("steamid")
        .first()
    )
    return first.select(
        pl.col("steamid"),
        pl.col("name"),
        pl.col("team_clan_name").alias("team_name"),
        pl.col("team_name").replace_strict(SIDES, default=None).alias("first_side"),
    ).sort("steamid")


def extract_players_and_ticks(
    parser: DemoParser, rounds: pl.DataFrame
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Sample from the first round start to the last round end; empty if the demo has no rounds."""
    if rounds.is_empty():
        raw = pl.DataFrame(
            schema={"tick": pl.Int32, "steamid": pl.UInt64, "name": pl.String}
            | {p: pl.String for p in ("team_name", "team_clan_name")}
            | {p: pl.Float32 for p in ("X", "Y", "Z", "yaw")}
            | {"is_alive": pl.Boolean, "health": pl.Int32, "last_place_name": pl.String}
        )
    else:
        ticks = sample_ticks(rounds["start_tick"].min(), rounds["end_tick"].max())
        raw = pl.from_pandas(parser.parse_ticks(TICK_PROPS, ticks=ticks))
    ticks = build_ticks(raw, rounds)
    return build_players(raw, ticks), ticks
