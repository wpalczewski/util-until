"""Metric G2 (docs/metrics.md): health one molotov or incendiary fire took.

Damage belongs to a fire when the thrower is the attacker, the weapon is `inferno` and the tick is
between the start and the end of that fire. Hits by the flying grenade have the weapon `molotov`
and are left out, like the in-flight hits of an HE in G1.
"""

import duckdb

# Result columns in the order of the Postgres table fire_damage (without match_id).
COLUMNS = (
    "grenade_id",
    "round",
    "grenade_type",
    "thrower_steamid",
    "enemy_health",
    "team_health",
    "self_health",
    "enemies_hit",
    "ignited",
    "ambiguous",
)

# The views grenades, damage and sides are created by load_match (worker.py).
FIRE_DAMAGE_SQL = """
WITH fires AS (
    SELECT
        grenade_id, round, grenade_type, thrower_steamid, detonate_tick, burn_end_tick,
        detonate_tick IS NOT NULL AS ignited,
        -- Two time ranges overlap when each one starts before the other ends.
        EXISTS (
            SELECT 1 FROM grenades AS other
            WHERE other.grenade_type IN ('molotov', 'incendiary')
                AND other.thrower_steamid = grenades.thrower_steamid
                AND other.grenade_id <> grenades.grenade_id
                AND other.detonate_tick <= grenades.burn_end_tick
                AND grenades.detonate_tick <= other.burn_end_tick
        ) AS ambiguous
    FROM grenades
    WHERE grenade_type IN ('molotov', 'incendiary')
),
-- Damage rows have no id of their own; without one, equal hits would look like a single hit.
inferno AS (
    SELECT row_number() OVER () AS hit_id, * FROM damage WHERE weapon = 'inferno'
),
hits AS (
    SELECT
        fires.grenade_id,
        inferno.victim_steamid,
        inferno.dmg_health,
        CASE
            WHEN inferno.victim_steamid = fires.thrower_steamid THEN 'self'
            WHEN victim.side = thrower.side THEN 'team'
            WHEN victim.side <> thrower.side THEN 'enemy'
        END AS relation  -- NULL when a side is unknown: such a hit is in no sum
    FROM fires
    JOIN inferno
        ON inferno.attacker_steamid = fires.thrower_steamid
        AND inferno.tick BETWEEN fires.detonate_tick AND fires.burn_end_tick
    LEFT JOIN sides AS thrower
        ON thrower.round = fires.round AND thrower.steamid = fires.thrower_steamid
    LEFT JOIN sides AS victim
        ON victim.round = fires.round AND victim.steamid = inferno.victim_steamid
    -- A hit inside two fires counts once, for the fire that started first.
    -- QUALIFY filters by a window function, like WHERE does by a plain column.
    QUALIFY row_number() OVER (
        PARTITION BY inferno.hit_id ORDER BY fires.detonate_tick, fires.grenade_id
    ) = 1
)
SELECT
    fires.grenade_id,
    fires.round,
    fires.grenade_type,
    fires.thrower_steamid,
    coalesce(sum(hits.dmg_health) FILTER (WHERE hits.relation = 'enemy'), 0) AS enemy_health,
    coalesce(sum(hits.dmg_health) FILTER (WHERE hits.relation = 'team'), 0) AS team_health,
    coalesce(sum(hits.dmg_health) FILTER (WHERE hits.relation = 'self'), 0) AS self_health,
    count(DISTINCT hits.victim_steamid) FILTER (WHERE hits.relation = 'enemy') AS enemies_hit,
    fires.ignited,
    fires.ambiguous
FROM fires
LEFT JOIN hits USING (grenade_id)
GROUP BY ALL  -- every selected column that is not an aggregate
ORDER BY fires.grenade_id
"""


def fire_damage(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """One row per molotov or incendiary of the match, columns as in COLUMNS."""
    return con.sql(FIRE_DAMAGE_SQL).fetchall()
