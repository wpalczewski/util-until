"""Kills and bomb events in one long table (events contract).

Facts this relies on (checked on three Mirage demos):
- The victim's inventory prop is already empty on the death tick; one tick earlier it still
  lists the grenades, one entry per grenade (two flashbangs = two "Flashbang" entries).
"""

import polars as pl
from demoparser2 import DemoParser

from parser_py.demo_io import read_event

POSITION = ["X", "Y", "Z"]
BOMB_EVENTS = ("bomb_planted", "bomb_defused", "bomb_exploded")
# Inventory item name -> events column. Decoys are left out, as in the grenades table.
VICTIM_GRENADE_COLUMNS = {
    "Smoke Grenade": "victim_smokes",
    "Flashbang": "victim_flashes",
    "High Explosive Grenade": "victim_hes",
    "Molotov": "victim_molotovs",
    "Incendiary Grenade": "victim_incendiaries",
}


def _xyz(prefix: str, target: str) -> list[pl.Expr]:
    """demoparser2 names attached props {prefix}_X; the contract uses {target}_x."""
    return [pl.col(f"{prefix}_{axis}").alias(f"{target}_{axis.lower()}") for axis in POSITION]


def build_kills(deaths: pl.DataFrame) -> pl.DataFrame:
    """deaths: player_death parsed with player=["X", "Y", "Z"]."""
    return deaths.select(
        [
            pl.col("tick"),
            pl.lit("kill").alias("event_type"),
            pl.col("attacker_steamid").alias("actor_steamid"),
            pl.col("attacker_name").alias("actor_name"),
            *_xyz("attacker", "actor"),
            pl.col("user_steamid").alias("victim_steamid"),
            pl.col("user_name").alias("victim_name"),
            *_xyz("user", "victim"),
            pl.col("assister_steamid"),
            pl.col("weapon"),
            pl.col("headshot"),
            pl.col("thrusmoke").alias("through_smoke"),
            pl.col("attackerblind").alias("attacker_blind"),
            pl.col("assistedflash").alias("assisted_flash"),
        ]
    )


def count_victim_grenades(kills: pl.DataFrame, inventory: pl.DataFrame) -> pl.DataFrame:
    """Add VICTIM_GRENADE_COLUMNS to kills (tick, victim_steamid).

    inventory: tick, steamid, inventory (list of item names) one tick before each death.
    """
    counts = inventory.select(
        tick=pl.col("tick") + 1,
        victim_steamid=pl.col("steamid").cast(pl.String),
        **{
            column: pl.col("inventory").list.count_matches(item).cast(pl.Int32)
            for item, column in VICTIM_GRENADE_COLUMNS.items()
        },
    )
    return kills.join(counts, on=["tick", "victim_steamid"], how="left")


def build_bomb_events(bomb: dict[str, pl.DataFrame]) -> pl.DataFrame:
    """bomb: event name -> frame parsed with player=["X", "Y", "Z"] (tick, site, user_*)."""
    frames = [
        df.select(
            [
                pl.col("tick"),
                pl.lit(name).alias("event_type"),
                pl.col("user_steamid").alias("actor_steamid"),
                pl.col("user_name").alias("actor_name"),
                *_xyz("user", "actor"),
                pl.col("site").alias("bomb_site_id"),
            ]
        )
        for name, df in bomb.items()
    ]
    return pl.concat(frames, how="diagonal_relaxed")


DEATH_SCHEMA = {
    "tick": pl.Int32,
    **{f"{who}_{c}": pl.String for who in ("attacker", "user") for c in ("steamid", "name")},
    **{f"{who}_{a}": pl.Float32 for who in ("attacker", "user") for a in POSITION},
    "assister_steamid": pl.String,
    "weapon": pl.String,
    **{flag: pl.Boolean for flag in ("headshot", "thrusmoke", "attackerblind", "assistedflash")},
}
BOMB_SCHEMA = {
    "tick": pl.Int32,
    "site": pl.Int32,
    "user_steamid": pl.String,
    "user_name": pl.String,
    **{f"user_{a}": pl.Float32 for a in POSITION},
}


def extract_events(parser: DemoParser) -> pl.DataFrame:
    """All radar events sorted by tick, without the round column (added by the caller)."""
    kills = build_kills(read_event(parser, "player_death", DEATH_SCHEMA, player=POSITION))
    before_death = sorted({t - 1 for t in kills["tick"]})
    if before_death:
        inventory = pl.from_pandas(parser.parse_ticks(["inventory"], ticks=before_death))
    else:
        inventory = pl.DataFrame(
            schema={"tick": pl.Int32, "steamid": pl.UInt64, "inventory": pl.List(pl.String)}
        )
    kills = count_victim_grenades(kills, inventory)
    bomb = build_bomb_events(
        {name: read_event(parser, name, BOMB_SCHEMA, player=POSITION) for name in BOMB_EVENTS}
    )
    return pl.concat([kills, bomb], how="diagonal_relaxed").sort("tick")
