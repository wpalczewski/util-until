"""Build the rounds table and assign rounds to anything that has a tick.

Facts this relies on (checked on three Mirage demos, pro and FACEIT):
- The match goes live at the last begin_new_match. FACEIT demos have a pre-match round and a restart
  before it, and their round_end "round" numbers are then one too high, so we ignore the event's
  round number and count the rounds that end after begin_new_match.
- round_end has one fake row at tick 0; round 1 starts one tick before begin_new_match.
- round_start can fire several times before a round; the last one before its round_end wins.
- round_officially_ended fires after round_end, except after the last round.
"""

import polars as pl
from demoparser2 import DemoParser

from parser_py.demo_io import read_event


def build_rounds(
    match_start_tick: int,
    round_starts: pl.DataFrame,
    freeze_ends: pl.DataFrame,
    round_ends: pl.DataFrame,
    officially_ended: pl.DataFrame,
) -> pl.DataFrame:
    """match_start_tick: tick of the last begin_new_match · round_starts: tick · freeze_ends: tick ·
    round_ends: tick, winner, reason · officially_ended: tick.
    Returns one row per round with the rounds contract columns."""
    ends = (
        round_ends.filter(pl.col("tick") > max(match_start_tick, 0))
        .select(
            end_tick=pl.col("tick").cast(pl.Int32),
            winner=pl.col("winner"),
            reason=pl.col("reason"),
        )
        .sort("end_tick")
        .with_row_index("round", offset=1)
        .with_columns(pl.col("round").cast(pl.Int32))
    )
    starts = (
        ends.join_asof(
            round_starts.select(start_tick=pl.col("tick").cast(pl.Int32)).sort("start_tick"),
            left_on="end_tick",
            right_on="start_tick",
            strategy="backward",
            allow_exact_matches=False,
        )
        .select("round", "start_tick")
        .drop_nulls("start_tick")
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
    new_match = read_event(parser, "begin_new_match", {"tick": pl.Int32})
    # No begin_new_match (e.g. recording started mid-match): keep every round.
    match_start_tick = new_match["tick"].max() if new_match.height else 0
    return build_rounds(
        match_start_tick,
        read_event(parser, "round_start", {"tick": pl.Int32}),
        read_event(parser, "round_freeze_end", {"tick": pl.Int32}),
        read_event(
            parser,
            "round_end",
            {"tick": pl.Int32, "winner": pl.String, "reason": pl.String},
        ),
        read_event(parser, "round_officially_ended", {"tick": pl.Int32}),
    )
