"""Metric G1 (docs/metrics.md): health one HE grenade took from enemies, teammates and the thrower.

Damage belongs to an HE when the thrower is the attacker, the weapon is `hegrenade` and the tick is
the grenade's detonate_tick. On our three demos every explosion hit is in exactly that tick; the few
1-2 HP hits while the grenade is still flying are not explosion damage and are left out.
"""

import duckdb

# Result columns in the order of the Postgres table he_damage (without match_id).
COLUMNS = (
    "grenade_id",
    "round",
    "thrower_steamid",
    "enemy_health",
    "team_health",
    "self_health",
    "enemies_hit",
    "ambiguous",
)

# The views grenades, damage and ticks are created by load_match (worker.py).
HE_DAMAGE_SQL = """
WITH he AS (
    SELECT
        grenade_id, round, thrower_steamid, detonate_tick,
        -- Two HEs of one thrower in one tick cannot be told apart: the first thrown gets it all.
        row_number() OVER (same_blast ORDER BY throw_tick, grenade_id) AS nth_in_blast,
        -- No ORDER BY here: with one, count(*) would be a running count (1, 2, ...).
        count(*) OVER same_blast > 1 AS ambiguous
    FROM grenades
    WHERE grenade_type = 'he'
    WINDOW same_blast AS (PARTITION BY thrower_steamid, detonate_tick)
),
-- A player's side does not change within a round (checked on our demos), so one per round.
sides AS (
    SELECT round, steamid, max(side) AS side FROM ticks GROUP BY round, steamid
),
hits AS (
    SELECT
        he.grenade_id,
        damage.victim_steamid,
        damage.dmg_health,
        CASE
            WHEN damage.victim_steamid = he.thrower_steamid THEN 'self'
            WHEN victim.side = thrower.side THEN 'team'
            WHEN victim.side <> thrower.side THEN 'enemy'
        END AS relation  -- NULL when a side is unknown: such a hit is in no sum
    FROM he
    JOIN damage
        ON damage.attacker_steamid = he.thrower_steamid
        AND damage.tick = he.detonate_tick
        AND damage.weapon = 'hegrenade'
    LEFT JOIN sides AS thrower
        ON thrower.round = he.round AND thrower.steamid = he.thrower_steamid
    LEFT JOIN sides AS victim
        ON victim.round = he.round AND victim.steamid = damage.victim_steamid
    WHERE he.nth_in_blast = 1
)
SELECT
    he.grenade_id,
    he.round,
    he.thrower_steamid,
    coalesce(sum(hits.dmg_health) FILTER (WHERE hits.relation = 'enemy'), 0) AS enemy_health,
    coalesce(sum(hits.dmg_health) FILTER (WHERE hits.relation = 'team'), 0) AS team_health,
    coalesce(sum(hits.dmg_health) FILTER (WHERE hits.relation = 'self'), 0) AS self_health,
    count(DISTINCT hits.victim_steamid) FILTER (WHERE hits.relation = 'enemy') AS enemies_hit,
    he.ambiguous
FROM he
LEFT JOIN hits USING (grenade_id)
GROUP BY he.grenade_id, he.round, he.thrower_steamid, he.ambiguous
ORDER BY he.grenade_id
"""


def he_damage(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """One row per HE grenade of the match, columns as in COLUMNS."""
    return con.sql(HE_DAMAGE_SQL).fetchall()
