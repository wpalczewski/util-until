"""Build the rounds table and assign rounds to anything that has a tick.

Facts this relies on (checked on a real Mirage demo):
- round_end has one fake row (round 0, tick 0); real rounds are round >= 1.
- round_start can appear twice for round 1 (tick 0 and the real start); the last one wins.
- round_officially_ended fires after round_end, except after the last round.
Warmup and knife rounds were not present in the pro demo, so no filter for them exists yet.
"""

import polars as pl
from demoparser2 import DemoParser

from parser_py.demo_io import read_event


def build_rounds(
    round_starts: pl.DataFrame,
    freeze_ends: pl.DataFrame,
    round_ends: pl.DataFrame,
    officially_ended: pl.DataFrame,
) -> pl.DataFrame:
    """round_starts: round, tick · freeze_ends: tick · round_ends: round, tick, winner, reason ·
    officially_ended: tick. Returns one row per round with the rounds contract columns."""
    ends = (
        round_ends.filter((pl.col("round") >= 1) & (pl.col("tick") > 0))
        .select(
            pl.col("round").cast(pl.Int32),
            end_tick=pl.col("tick").cast(pl.Int32),
            winner=pl.col("winner"),
            reason=pl.col("reason"),
        )
        .sort("round")
    )
    starts = (
        round_starts.select(
            pl.col("round").cast(pl.Int32), start_tick=pl.col("tick").cast(pl.Int32)
        )
        .join(ends.select("round", "end_tick"), on="round")
        .filter(pl.col("start_tick") < pl.col("end_tick"))
        .group_by("round")
        .agg(pl.col("start_tick").max())
    )
    freeze = (
        ends.join(starts, on="round")
        .join(freeze_ends.select(freeze_end_tick=pl.col("tick").cast(pl.Int32)), how="cross")
        .filter(pl.col("freeze_end_tick").is_between(pl.col("start_tick"), pl.col("end_tick")))
        .group_by("round")
        .agg(pl.col("freeze_end_tick").min())
    )
    official = (
        ends.with_columns(next_end=pl.col("end_tick").shift(-1))
        .join(officially_ended.select(official_end_tick=pl.col("tick").cast(pl.Int32)), how="cross")
        .filter(
            (pl.col("official_end_tick") >= pl.col("end_tick"))
            & (pl.col("next_end").is_null() | (pl.col("official_end_tick") < pl.col("next_end")))
        )
        .group_by("round")
        .agg(pl.col("official_end_tick").min())
    )
    return (
        ends.join(starts, on="round")
        .join(freeze, on="round", how="left")
        .join(official, on="round", how="left")
        .select(
            "round",
            "start_tick",
            "freeze_end_tick",
            "end_tick",
            "official_end_tick",
            "winner",
            "reason",
        )
        .sort("round")
    )


def assign_round(df: pl.DataFrame, tick_column: str, rounds: pl.DataFrame) -> pl.DataFrame:
    """Add a round column: the last round whose start_tick <= tick (null before round 1).

    A round lasts from its start until the next round starts, so throws and kills after
    round_end (before the next round) still belong to it. Rows come back sorted by tick.
    """
    starts = rounds.select("round", "start_tick").sort("start_tick")
    return (
        df.with_columns(_tick=pl.col(tick_column).cast(pl.Int32))
        .sort("_tick")
        .join_asof(starts, left_on="_tick", right_on="start_tick", strategy="backward")
        .drop("_tick", "start_tick")
    )


def extract_rounds(parser: DemoParser) -> pl.DataFrame:
    return build_rounds(
        read_event(parser, "round_start", {"round": pl.Int32, "tick": pl.Int32}),
        read_event(parser, "round_freeze_end", {"tick": pl.Int32}),
        read_event(
            parser,
            "round_end",
            {"round": pl.Int32, "tick": pl.Int32, "winner": pl.String, "reason": pl.String},
        ),
        read_event(parser, "round_officially_ended", {"tick": pl.Int32}),
    )
