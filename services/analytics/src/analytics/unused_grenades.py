"""Metric G4 (docs/metrics.md): grenades a player still carried when they died.

The parser already counts them for every death (events.victim_*). Here we only choose which deaths
count: FACEIT demos also have deaths that are not losses in the game, e.g. before the freeze end.
"""

import duckdb

# Result columns in the order of the Postgres table unused_grenades (without match_id).
COLUMNS = (
    "round",
    "victim_steamid",
    "side",
    "tick",
    "smokes",
    "flashes",
    "hes",
    "molotovs",
    "incendiaries",
)

# The views events, rounds and sides are created by load_match (worker.py).
UNUSED_GRENADES_SQL = """
SELECT
    events.round,
    events.victim_steamid,
    sides.side,
    events.tick,
    events.victim_smokes AS smokes,
    events.victim_flashes AS flashes,
    events.victim_hes AS hes,
    events.victim_molotovs AS molotovs,
    events.victim_incendiaries AS incendiaries
FROM events
JOIN rounds ON rounds.round = events.round
LEFT JOIN sides ON sides.round = events.round AND sides.steamid = events.victim_steamid
WHERE events.event_type = 'kill'
    AND events.victim_steamid IS NOT NULL
    -- The round is not played yet during the freeze time. The contract allows a round without
    -- freeze_end_tick; then all its deaths stay.
    AND events.tick >= coalesce(rounds.freeze_end_tick, rounds.start_tick)
    -- After the round only `world` is left out; a bomb explosion or a late kill is a real loss.
    AND NOT (events.weapon = 'world' AND events.tick > rounds.end_tick)
-- A second death of the same player in a round does not count. WHERE runs before the window
-- function, so a left out freeze time death does not take the first place.
QUALIFY row_number() OVER (
    PARTITION BY events.round, events.victim_steamid ORDER BY events.tick
) = 1
ORDER BY events.tick, events.victim_steamid
"""


def unused_grenades(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """One row per counted death of the match, columns as in COLUMNS."""
    return con.sql(UNUSED_GRENADES_SQL).fetchall()
