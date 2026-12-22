"""Unit tests on small, hand-made frames shaped like demoparser2 output."""

import polars as pl

from parser_py.grenades import (
    attach_burn_end,
    attach_detonations,
    attach_throw_events,
    attach_throw_state,
    split_into_throws,
)

PLAYER_A = 76561198000000001
PLAYER_B = 76561198000000002


def projectiles(rows: list[tuple[int, int, int]]) -> pl.DataFrame:
    return pl.DataFrame(
        rows,
        schema={"grenade_entity_id": pl.Int32, "tick": pl.Int32, "steamid": pl.UInt64},
        orient="row",
    )


def test_reused_entity_id_splits_into_separate_throws() -> None:
    raw = projectiles(
        [
            (7, 10, PLAYER_A),
            (7, 11, PLAYER_A),
            (7, 12, PLAYER_A),
            (7, 50, PLAYER_B),
            (7, 51, PLAYER_B),
        ]
    )

    throws = split_into_throws(raw).sort("start_tick")

    assert throws.select("steamid", "start_tick", "end_tick").rows() == [
        (PLAYER_A, 10, 12),
        (PLAYER_B, 50, 51),
    ]


def test_throw_takes_type_from_the_throwers_last_grenade_weapon_fire() -> None:
    raw = projectiles([(1, 10, PLAYER_A), (2, 30, PLAYER_A), (3, 30, PLAYER_B)])
    throws = split_into_throws(raw)
    # weapon_fire comes a few ticks before the projectile's first tick.
    weapon_fires = pl.DataFrame(
        {
            "tick": [4, 22, 24, 25],
            "user_steamid": [str(PLAYER_A), str(PLAYER_A), str(PLAYER_B), str(PLAYER_A)],
            "user_name": ["a", "a", "b", "a"],
            "weapon": ["weapon_molotov", "weapon_incgrenade", "weapon_decoy", "weapon_ak47"],
        }
    )

    result = attach_throw_events(throws, weapon_fires).sort("start_tick")

    # A's rifle shot is ignored; B's decoy is matched but not extracted.
    assert result.select("steamid", "start_tick", "grenade_type", "thrower_name").rows() == [
        (PLAYER_A, 10, "molotov", "a"),
        (PLAYER_A, 30, "incendiary", "a"),
    ]


def test_detonation_goes_to_the_throw_whose_ticks_contain_it() -> None:
    throws = pl.DataFrame(
        {
            "grenade_entity_id": [7, 7],
            "steamid": [PLAYER_A, PLAYER_B],
            "start_tick": [10, 50],
            "end_tick": [20, 60],
            "grenade_type": ["he", "he"],
        }
    )
    dets = pl.DataFrame({"entityid": [7], "tick": [61], "x": [1.0], "y": [2.0], "z": [3.0]})
    no_fire = pl.DataFrame(
        schema={
            "entityid": pl.Int32,
            "tick": pl.Int32,
            "user_steamid": pl.String,
            "x": pl.Float64,
            "y": pl.Float64,
            "z": pl.Float64,
        }
    )

    result = attach_detonations(throws, dets, no_fire).sort("start_tick")

    assert result["detonate_tick"].to_list() == [None, 61]


def test_fire_start_matched_by_thrower_right_after_flight_end() -> None:
    throws = pl.DataFrame(
        {
            "grenade_entity_id": [3, 4],
            "steamid": [PLAYER_A, PLAYER_A],
            "start_tick": [10, 100],
            "end_tick": [40, 130],
            "grenade_type": ["molotov", "incendiary"],
        }
    )
    no_dets = pl.DataFrame(
        schema={
            "entityid": pl.Int32,
            "tick": pl.Int32,
            "x": pl.Float64,
            "y": pl.Float64,
            "z": pl.Float64,
        }
    )
    fires = pl.DataFrame(
        {
            "entityid": [90, 91],
            "tick": [41, 500],
            "user_steamid": [str(PLAYER_A)] * 2,
            "x": [5.0, 6.0],
            "y": [5.0, 6.0],
            "z": [5.0, 6.0],
        }
    )

    result = attach_detonations(throws, no_dets, fires).sort("start_tick")

    assert result["detonate_tick"].to_list() == [41, None]


def test_throw_velocity_is_position_change_from_previous_tick() -> None:
    throws = pl.DataFrame({"steamid": [PLAYER_A], "start_tick": [100]})
    player_ticks = pl.DataFrame(
        {
            "steamid": [PLAYER_A, PLAYER_A],
            "tick": [99, 100],
            "X": [10.0, 13.0],
            "Y": [0.0, -4.0],
            "Z": [5.0, 5.0],
            "pitch": [0.0, -10.0],
            "yaw": [0.0, 90.0],
            "duck_amount": [0.0, 0.0],
            "ducking": [False, False],
            "is_airborne": [False, True],
            "last_place_name": ["Ramp", "TopofMid"],
        }
    )

    row = attach_throw_state(throws, player_ticks).row(0, named=True)

    assert (row["vel_x"], row["vel_y"], row["vel_z"]) == (3.0, -4.0, 0.0)
    assert row["pitch"] == -10.0
    assert row["is_airborne"] is True
    assert row["throw_place"] == "TopofMid"


def test_burn_end_is_first_expire_of_the_same_fire_after_detonation() -> None:
    throws = pl.DataFrame(
        {
            "grenade_entity_id": [3, 4, 5],
            "start_tick": [10, 100, 200],
            "grenade_type": ["molotov", "incendiary", "he"],
            "detonate_tick": [41, 130, 230],
            "fire_entity_id": [90, 91, None],
        }
    )
    # Fire 90: an older expire (reused entity id) and two later ones; fire 91 never expires.
    fire_ends = pl.DataFrame({"entityid": [90, 90, 90], "tick": [5, 400, 900]})

    result = attach_burn_end(throws, fire_ends).sort("start_tick")

    assert result["burn_end_tick"].to_list() == [400, None, None]
    assert "fire_entity_id" not in result.columns
