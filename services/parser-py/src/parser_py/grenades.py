"""Extract thrown grenades and their trajectories from a demo.

Facts this relies on (checked on Mirage demos, see notebooks/01_first_demo.ipynb):
- parse_grenades() returns in-hand grenades and flying projectiles;
  only *Projectile rows have positions.
- The engine reuses projectile entity ids, so one throw = entity id + an unbroken run of ticks.
- A projectile's first tick equals the tick of its grenade_thrown event, but FACEIT demos have no
  grenade_thrown. Every throw has a weapon_fire with the grenade weapon 5-14 ticks before the
  projectile's first tick; matching the thrower's last such weapon_fire gives the same throws, types
  and names as grenade_thrown in the pro demo (464/464). Only weapon_fire tells molotov from
  incendiary: both fly as CMolotovProjectile.
- smoke/HE/flash detonation events carry the projectile entity id; inferno_startburn does not,
  it fires for the thrower right after the molotov projectile's last tick.
- inferno_startburn and inferno_expire carry the same entity id (the fire, not the projectile).
"""

import polars as pl
from demoparser2 import DemoParser

from parser_py.demo_io import read_event

# weapon_fire "weapon" -> our grenade_type. Decoys are matched (so they use up their own
# weapon_fire) but not extracted.
GRENADE_TYPES = {
    "weapon_smokegrenade": "smoke",
    "weapon_flashbang": "flash",
    "weapon_hegrenade": "he",
    "weapon_molotov": "molotov",
    "weapon_incgrenade": "incendiary",
}
GRENADE_WEAPONS = [*GRENADE_TYPES, "weapon_decoy"]
ENTITY_DETONATIONS = ("smokegrenade_detonate", "hegrenade_detonate", "flashbang_detonate")
FIRE_START = "inferno_startburn"
FIRE_END = "inferno_expire"
# Detonation events were observed on the projectile's last tick or one tick after it.
DETONATION_TOLERANCE_TICKS = 1
THROW_STATE_PROPS = [
    "X",
    "Y",
    "Z",
    "pitch",
    "yaw",
    "duck_amount",
    "ducking",
    "is_airborne",
    "last_place_name",
]


def split_into_throws(projectiles: pl.DataFrame) -> pl.DataFrame:
    """One row per throw from projectile rows (grenade_entity_id, tick, steamid).

    Returns grenade_entity_id, steamid, start_tick, end_tick.
    """
    ticks = projectiles.select("grenade_entity_id", "tick", "steamid").unique()
    return (
        ticks.sort("grenade_entity_id", "tick")
        .with_columns(
            run=(pl.col("tick").diff().over("grenade_entity_id").fill_null(0) != 1)
            .cum_sum()
            .over("grenade_entity_id")
        )
        .group_by("grenade_entity_id", "run")
        .agg(
            steamid=pl.col("steamid").first(),
            start_tick=pl.col("tick").min(),
            end_tick=pl.col("tick").max(),
        )
        .drop("run")
    )


def attach_throw_events(throws: pl.DataFrame, weapon_fires: pl.DataFrame) -> pl.DataFrame:
    """Add thrower_name and grenade_type from the thrower's last grenade weapon_fire before it.

    weapon_fires: weapon_fire rows (tick, user_steamid, user_name, weapon).
    Keeps only throws with a matching event and a supported grenade type.
    """
    fires = (
        weapon_fires.filter(pl.col("weapon").is_in(GRENADE_WEAPONS))
        .select(
            fire_tick=pl.col("tick").cast(pl.Int32),
            steamid=pl.col("user_steamid").cast(pl.UInt64),
            thrower_name=pl.col("user_name"),
            grenade_type=pl.col("weapon").replace_strict(GRENADE_TYPES, default=None),
        )
        .sort("fire_tick")
    )
    return (
        throws.with_columns(pl.col("start_tick").cast(pl.Int32))
        .sort("start_tick")
        # Both sides are sorted above; polars cannot verify that itself when "by" is used.
        .join_asof(
            fires, left_on="start_tick", right_on="fire_tick", by="steamid", check_sortedness=False
        )
        .drop("fire_tick")
        .drop_nulls("grenade_type")
    )


def attach_detonations(
    throws: pl.DataFrame, entity_detonations: pl.DataFrame, fire_starts: pl.DataFrame
) -> pl.DataFrame:
    """Add detonate_tick/x/y/z and fire_entity_id (molotov/incendiary only).

    Both event frames have entityid, tick, user_steamid, x, y, z.
    """
    in_window = pl.col("tick").is_between(
        pl.col("start_tick"), pl.col("end_tick") + DETONATION_TOLERANCE_TICKS
    )
    by_entity = throws.join(
        entity_detonations.select("entityid", "tick", "x", "y", "z"),
        left_on="grenade_entity_id",
        right_on="entityid",
    ).filter(in_window)
    by_thrower = (
        throws.filter(pl.col("grenade_type").is_in(["molotov", "incendiary"]))
        .join(
            fire_starts.select(
                "tick",
                "x",
                "y",
                "z",
                steamid=pl.col("user_steamid").cast(pl.UInt64),
                fire_entity_id=pl.col("entityid"),
            ),
            on="steamid",
        )
        .filter(pl.col("tick").is_between(pl.col("end_tick"), pl.col("end_tick") + 1))
    )
    detonations = (
        pl.concat([by_entity, by_thrower], how="diagonal_relaxed")
        .sort("tick")
        .group_by("grenade_entity_id", "start_tick")
        .first()
        .select(
            "grenade_entity_id",
            "start_tick",
            detonate_tick=pl.col("tick"),
            detonate_x=pl.col("x"),
            detonate_y=pl.col("y"),
            detonate_z=pl.col("z"),
            fire_entity_id=pl.col("fire_entity_id"),
        )
    )
    return throws.join(detonations, on=["grenade_entity_id", "start_tick"], how="left")


def attach_burn_end(throws: pl.DataFrame, fire_ends: pl.DataFrame) -> pl.DataFrame:
    """Add burn_end_tick: the first inferno_expire of the fire entity after detonate_tick.

    throws: output of attach_detonations. fire_ends: inferno_expire rows (entityid, tick).
    Drops fire_entity_id, which only links the two events.
    """
    burn_ends = (
        throws.drop_nulls("fire_entity_id")
        .join(
            fire_ends.select(fire_entity_id=pl.col("entityid"), burn_end_tick=pl.col("tick")),
            on="fire_entity_id",
        )
        .filter(pl.col("burn_end_tick") > pl.col("detonate_tick"))
        .group_by("grenade_entity_id", "start_tick")
        .agg(pl.col("burn_end_tick").min())
    )
    return throws.join(burn_ends, on=["grenade_entity_id", "start_tick"], how="left").drop(
        "fire_entity_id"
    )


def attach_throw_state(throws: pl.DataFrame, player_ticks: pl.DataFrame) -> pl.DataFrame:
    """Add thrower position, angles, velocity and stance at the throw tick.

    player_ticks: parse_ticks(THROW_STATE_PROPS) rows for each throw tick and the tick before it.
    Velocity is the position change from the previous tick (game units per tick).
    """
    now = player_ticks.select(
        "steamid",
        start_tick=pl.col("tick"),
        throw_x=pl.col("X"),
        throw_y=pl.col("Y"),
        throw_z=pl.col("Z"),
        pitch=pl.col("pitch"),
        yaw=pl.col("yaw"),
        duck_amount=pl.col("duck_amount"),
        is_ducking=pl.col("ducking"),
        is_airborne=pl.col("is_airborne"),
        throw_place=pl.col("last_place_name"),
    )
    before = player_ticks.select(
        "steamid",
        start_tick=pl.col("tick") + 1,
        prev_x=pl.col("X"),
        prev_y=pl.col("Y"),
        prev_z=pl.col("Z"),
    )
    return (
        throws.join(now, on=["steamid", "start_tick"], how="left")
        .join(before, on=["steamid", "start_tick"], how="left")
        .with_columns(
            vel_x=pl.col("throw_x") - pl.col("prev_x"),
            vel_y=pl.col("throw_y") - pl.col("prev_y"),
            vel_z=pl.col("throw_z") - pl.col("prev_z"),
        )
        .drop("prev_x", "prev_y", "prev_z")
    )


def build_paths(throws: pl.DataFrame, projectiles: pl.DataFrame) -> pl.DataFrame:
    """Trajectory rows (grenade_id, tick, x, y, z) for throws that already have grenade_id."""
    return (
        projectiles.drop_nulls(["x", "y", "z"])
        .join(
            throws.select("grenade_id", "grenade_entity_id", "start_tick", "end_tick"),
            on="grenade_entity_id",
        )
        .filter(pl.col("tick").is_between(pl.col("start_tick"), pl.col("end_tick")))
        .select("grenade_id", "tick", "x", "y", "z")
        .unique(["grenade_id", "tick"])
        .sort("grenade_id", "tick")
    )


EVENT_SCHEMA = {
    "entityid": pl.Int32,
    "tick": pl.Int32,
    "user_steamid": pl.String,
    "user_name": pl.String,
    "weapon": pl.String,
    "x": pl.Float32,
    "y": pl.Float32,
    "z": pl.Float32,
}


def _event(parser: DemoParser, name: str) -> pl.DataFrame:
    return read_event(parser, name, EVENT_SCHEMA)


def extract_grenades(parser: DemoParser) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Return (grenades, grenade_paths) DataFrames matching the contract columns."""
    projectiles = pl.from_pandas(parser.parse_grenades()).filter(
        pl.col("grenade_type").str.ends_with("Projectile")
    )
    throws = attach_throw_events(split_into_throws(projectiles), _event(parser, "weapon_fire"))

    entity_detonations = pl.concat(
        _event(parser, name).select("entityid", "tick", "x", "y", "z")
        for name in ENTITY_DETONATIONS
    )
    throws = attach_detonations(throws, entity_detonations, _event(parser, FIRE_START))
    throws = attach_burn_end(throws, _event(parser, FIRE_END))

    # Each throw tick plus the tick before it (needed for velocity).
    starts = throws["start_tick"].to_list()
    throw_ticks = sorted(set(starts) | {t - 1 for t in starts})
    player_ticks = pl.from_pandas(parser.parse_ticks(THROW_STATE_PROPS, ticks=throw_ticks))
    throws = attach_throw_state(throws, player_ticks)

    throws = throws.sort("start_tick", "steamid").with_row_index("grenade_id", offset=1)
    grenades = throws.rename(
        {"start_tick": "throw_tick", "end_tick": "projectile_end_tick"}
    ).with_columns(thrower_steamid=pl.col("steamid").cast(pl.String))
    return grenades, build_paths(throws, projectiles)
