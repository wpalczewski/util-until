"""Metric G3 (docs/metrics.md): whom one flashbang blinded and how many kills it assisted.

The parser already finds the blinded players (flash_blinds). Here we keep the ones that were alive,
split them into enemies, teammates and the thrower, and credit flash assists to a single flash.
"""

import duckdb

# Result columns in the order of the Postgres table flash_effects (without match_id).
COLUMNS = (
    "grenade_id",
    "round",
    "thrower_steamid",
    "enemies_blinded",
    "enemy_duration_sum",
    "enemy_duration_max",
    "teammates_blinded",
    "self_blinded",
    "assisted_kills",
    "ambiguous",
)

# The views grenades, flash_blinds, ticks, events and sides are created by load_match (worker.py).
FLASH_EFFECTS_SQL = """
WITH flashes AS (
    SELECT
        grenade_id, round, thrower_steamid,
        -- The parser leaves grenade_id of a blind empty when two flashes share a tick.
        detonate_tick IS NOT NULL
            AND count(*) OVER (PARTITION BY detonate_tick) > 1 AS ambiguous
    FROM grenades
    WHERE grenade_type = 'flash'
),
blinds AS (
    SELECT
        flashes.grenade_id,
        flashes.round,
        flashes.thrower_steamid,
        flash_blinds.tick,
        flash_blinds.steamid,
        flash_blinds.flash_duration,
        CASE
            WHEN flash_blinds.steamid = flashes.thrower_steamid THEN 'self'
            WHEN blinded.side = thrower.side THEN 'team'
            WHEN blinded.side <> thrower.side THEN 'enemy'
        END AS relation  -- NULL when a side is unknown: such a blind is in no count
    FROM flash_blinds
    JOIN flashes USING (grenade_id)
    -- ticks has every 8th tick only. ASOF picks one row per blind: the player's last known
    -- state at or before the flash.
    ASOF JOIN ticks AS state
        ON state.steamid = flash_blinds.steamid AND state.tick <= flash_blinds.tick
    LEFT JOIN sides AS thrower
        ON thrower.round = flashes.round AND thrower.steamid = flashes.thrower_steamid
    LEFT JOIN sides AS blinded
        ON blinded.round = flashes.round AND blinded.steamid = flash_blinds.steamid
    WHERE state.is_alive
),
per_flash AS (
    SELECT
        grenade_id,
        count(*) FILTER (WHERE relation = 'enemy') AS enemies_blinded,
        sum(flash_duration) FILTER (WHERE relation = 'enemy') AS enemy_duration_sum,
        max(flash_duration) FILTER (WHERE relation = 'enemy') AS enemy_duration_max,
        count(*) FILTER (WHERE relation = 'team') AS teammates_blinded,
        count(*) FILTER (WHERE relation = 'self') > 0 AS self_blinded
    FROM blinds
    GROUP BY grenade_id
),
-- Kills need an id: a player can die twice in one round (it happens in our FACEIT demos).
flash_kills AS (
    SELECT row_number() OVER () AS kill_id, round, tick, victim_steamid, assister_steamid
    FROM events
    WHERE event_type = 'kill' AND assisted_flash
),
-- One row per flash-assisted kill: the assister's last flash that blinded the victim before it.
assists AS (
    SELECT blinds.grenade_id
    FROM flash_kills
    JOIN blinds
        ON blinds.thrower_steamid = flash_kills.assister_steamid
        AND blinds.steamid = flash_kills.victim_steamid
        AND blinds.round = flash_kills.round
        AND blinds.tick <= flash_kills.tick
    QUALIFY row_number() OVER (PARTITION BY flash_kills.kill_id ORDER BY blinds.tick DESC) = 1
),
assists_per_flash AS (
    SELECT grenade_id, count(*) AS assisted_kills FROM assists GROUP BY grenade_id
)
-- coalesce: a flash without blinds or assists has no row in the joined tables, so it gets 0.
-- CASE without ELSE gives NULL: for an ambiguous flash the answer is unknown.
SELECT
    flashes.grenade_id,
    flashes.round,
    flashes.thrower_steamid,
    CASE WHEN NOT ambiguous THEN coalesce(enemies_blinded, 0) END AS enemies_blinded,
    CASE WHEN NOT ambiguous THEN coalesce(enemy_duration_sum, 0) END AS enemy_duration_sum,
    CASE WHEN NOT ambiguous THEN coalesce(enemy_duration_max, 0) END AS enemy_duration_max,
    CASE WHEN NOT ambiguous THEN coalesce(teammates_blinded, 0) END AS teammates_blinded,
    CASE WHEN NOT ambiguous THEN coalesce(self_blinded, false) END AS self_blinded,
    CASE WHEN NOT ambiguous THEN coalesce(assisted_kills, 0) END AS assisted_kills,
    ambiguous
FROM flashes
LEFT JOIN per_flash USING (grenade_id)
LEFT JOIN assists_per_flash USING (grenade_id)
ORDER BY flashes.grenade_id
"""


def flash_effects(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """One row per flash of the match, columns as in COLUMNS."""
    return con.sql(FLASH_EFFECTS_SQL).fetchall()
