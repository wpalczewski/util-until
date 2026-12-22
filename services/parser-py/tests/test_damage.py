"""Unit tests for damage on hand-made frames shaped like demoparser2 output."""

import polars as pl

from parser_py.damage import HURT_SCHEMA, build_damage


def test_damage_renames_columns_and_keeps_missing_attacker() -> None:
    hurt = pl.DataFrame(
        [
            (200, None, "2", "planted_c4", 40, 0, 60, "generic"),
            (100, "1", "2", "hegrenade", 25, 5, 75, "generic"),
        ],
        schema=HURT_SCHEMA,
        orient="row",
    )

    damage = build_damage(hurt)

    assert damage.columns == [
        "tick",
        "attacker_steamid",
        "victim_steamid",
        "weapon",
        "dmg_health",
        "dmg_armor",
        "health_after",
        "hitgroup",
    ]
    assert damage.select("tick", "attacker_steamid", "health_after").rows() == [
        (100, "1", 75),
        (200, None, 60),
    ]
