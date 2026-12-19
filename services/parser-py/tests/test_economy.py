"""Unit tests for economy on hand-made frames shaped like demoparser2 output."""

import polars as pl

from parser_py.economy import build_economy


def test_economy_reads_freeze_end_values_and_spending_at_round_end() -> None:
    rounds = pl.DataFrame(
        {"round": [1, 2], "freeze_end_tick": [100, None], "end_tick": [500, 900]},
        schema={"round": pl.Int32, "freeze_end_tick": pl.Int32, "end_tick": pl.Int32},
    )
    props = pl.DataFrame(
        [
            (100, 1, 4700, 300, 4500),
            (500, 1, 3000, 300, 4800),  # bought more after freeze time
            (900, 1, 0, 0, 0),
        ],
        schema={
            "tick": pl.Int32,
            "steamid": pl.UInt64,
            "current_equip_value": pl.Int32,
            "balance": pl.Int32,
            "cash_spent_this_round": pl.Int32,
        },
        orient="row",
    )

    economy = build_economy(rounds, props)

    # Round 2 has no freeze_end_tick, so it gets no rows.
    assert economy.rows() == [(1, "1", 4700, 300, 4800)]
