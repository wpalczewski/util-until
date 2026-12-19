"""Every player_hurt event as one row (damage contract).

Facts this relies on (checked on three Mirage demos):
- attacker_steamid is null only for damage without an attacker (planted_c4, world damage
  with an empty weapon name).
- user_steamid (the victim) can be null too: 3 hits in one FACEIT demo had no victim entity.
- Grenade damage uses weapon names hegrenade and inferno (molotov and incendiary fire).
"""

import polars as pl
from demoparser2 import DemoParser

from parser_py.demo_io import read_event

HURT_SCHEMA = {
    "tick": pl.Int32,
    "attacker_steamid": pl.String,
    "user_steamid": pl.String,
    "weapon": pl.String,
    "dmg_health": pl.Int32,
    "dmg_armor": pl.Int32,
    "health": pl.Int32,
    "hitgroup": pl.String,
}


def build_damage(hurt: pl.DataFrame) -> pl.DataFrame:
    """hurt: player_hurt rows (HURT_SCHEMA). Returns damage columns without round."""
    return hurt.select(
        pl.col("tick"),
        attacker_steamid=pl.col("attacker_steamid"),
        victim_steamid=pl.col("user_steamid"),
        weapon=pl.col("weapon"),
        dmg_health=pl.col("dmg_health"),
        dmg_armor=pl.col("dmg_armor"),
        health_after=pl.col("health"),
        hitgroup=pl.col("hitgroup"),
    ).sort("tick")


def extract_damage(parser: DemoParser) -> pl.DataFrame:
    return build_damage(read_event(parser, "player_hurt", HURT_SCHEMA))
