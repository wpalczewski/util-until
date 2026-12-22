"""Money and equipment of every player in every round (economy contract).

Props are read only at two ticks per round: freeze_end_tick (what the player bought before the
round went live) and end_tick (cash_spent_this_round also counts purchases after freeze time).
"""

import polars as pl
from demoparser2 import DemoParser

PROPS = ["current_equip_value", "balance", "cash_spent_this_round"]


def build_economy(rounds: pl.DataFrame, props: pl.DataFrame) -> pl.DataFrame:
    """rounds: the rounds table. props: tick, steamid and PROPS at freeze end and end ticks.

    One row per player per round that has a freeze_end_tick.
    """
    at_freeze_end = rounds.drop_nulls("freeze_end_tick").join(
        props.select(
            freeze_end_tick=pl.col("tick"),
            steamid=pl.col("steamid"),
            equip_value_freeze_end=pl.col("current_equip_value"),
            balance_freeze_end=pl.col("balance"),
        ),
        on="freeze_end_tick",
    )
    at_end = props.select(
        end_tick=pl.col("tick"),
        steamid=pl.col("steamid"),
        cash_spent=pl.col("cash_spent_this_round"),
    )
    return (
        at_freeze_end.join(at_end, on=["end_tick", "steamid"], how="left")
        .select(
            "round",
            pl.col("steamid").cast(pl.String),
            "equip_value_freeze_end",
            "balance_freeze_end",
            "cash_spent",
        )
        .sort("round", "steamid")
    )


def extract_economy(parser: DemoParser, rounds: pl.DataFrame) -> pl.DataFrame:
    ticks = sorted(set(rounds["freeze_end_tick"].drop_nulls()) | set(rounds["end_tick"]))
    if not ticks:
        props = pl.DataFrame(
            schema={"tick": pl.Int32, "steamid": pl.UInt64} | {p: pl.Int32 for p in PROPS}
        )
    else:
        props = pl.from_pandas(parser.parse_ticks(PROPS, ticks=ticks))
    return build_economy(rounds, props)
