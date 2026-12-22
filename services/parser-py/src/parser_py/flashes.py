"""Players blinded by each flashbang (flash_blinds contract).

Facts this relies on (checked on three Mirage demos):
- The flash_duration prop of a blinded player changes on the flash's detonation tick.
- Pairs (player, flash) found this way equal the player_blind events, with the same values,
  in both FACEIT demos. The pro demo has no player_blind event, so we use the prop everywhere.
- The new value can be lower than the old one, so the test is "changed", not "increased".
"""

import polars as pl
from demoparser2 import DemoParser

PROPS = ["flash_duration"]


def build_flash_blinds(flashes: pl.DataFrame, props: pl.DataFrame) -> pl.DataFrame:
    """flashes: grenade_id, detonate_tick of detonated flashes.
    props: tick, steamid, flash_duration at every detonation tick and the tick before it.

    Returns grenade_id, tick, steamid, flash_duration (without round).
    """
    # Two flashes on one tick blind players together; we cannot tell which flash did it.
    by_tick = flashes.group_by(pl.col("detonate_tick").alias("tick")).agg(
        grenade_id=pl.when(pl.len() == 1).then(pl.col("grenade_id").first())
    )
    now = props.select("tick", "steamid", "flash_duration")
    before = props.select(pl.col("tick") + 1, "steamid", before=pl.col("flash_duration"))
    return (
        now.join(by_tick, on="tick")
        .join(before, on=["tick", "steamid"])
        .filter(pl.col("flash_duration") != pl.col("before"))
        .select(
            "grenade_id",
            "tick",
            pl.col("steamid").cast(pl.String),
            "flash_duration",
        )
        .sort("tick", "steamid")
    )


def extract_flash_blinds(parser: DemoParser, grenades: pl.DataFrame) -> pl.DataFrame:
    """grenades: the grenades table (needs grenade_id, grenade_type, detonate_tick)."""
    flashes = grenades.filter(
        (pl.col("grenade_type") == "flash") & pl.col("detonate_tick").is_not_null()
    ).select("grenade_id", "detonate_tick")
    detonations = flashes["detonate_tick"].to_list()
    ticks = sorted(set(detonations) | {t - 1 for t in detonations})
    if not ticks:
        props = pl.DataFrame(
            schema={"tick": pl.Int32, "steamid": pl.UInt64, "flash_duration": pl.Float32}
        )
    else:
        props = pl.from_pandas(parser.parse_ticks(PROPS, ticks=ticks))
    return build_flash_blinds(flashes, props)
