"""Small hand-made Parquet files of one match, written with DuckDB like the parser would."""

from collections.abc import Callable
from pathlib import Path

import duckdb
import pytest

# Only the columns the metrics read; types as in contracts/parquet/*.schema.json.
COLUMNS = {
    "grenades": {
        "grenade_id": "INTEGER",
        "round": "INTEGER",
        "grenade_type": "VARCHAR",
        "thrower_steamid": "VARCHAR",
        "throw_tick": "INTEGER",
        "detonate_tick": "INTEGER",
        "burn_end_tick": "INTEGER",
    },
    "damage": {
        "tick": "INTEGER",
        "round": "INTEGER",
        "attacker_steamid": "VARCHAR",
        "victim_steamid": "VARCHAR",
        "weapon": "VARCHAR",
        "dmg_health": "INTEGER",
    },
    "ticks": {
        "tick": "INTEGER",
        "round": "INTEGER",
        "steamid": "VARCHAR",
        "side": "VARCHAR",
        "is_alive": "BOOLEAN",
    },
    "flash_blinds": {
        "grenade_id": "INTEGER",
        "tick": "INTEGER",
        "round": "INTEGER",
        "steamid": "VARCHAR",
        "flash_duration": "FLOAT",
    },
    "events": {
        "tick": "INTEGER",
        "round": "INTEGER",
        "event_type": "VARCHAR",
        "victim_steamid": "VARCHAR",
        "assister_steamid": "VARCHAR",
        "assisted_flash": "BOOLEAN",
        "weapon": "VARCHAR",
        "victim_smokes": "INTEGER",
        "victim_flashes": "INTEGER",
        "victim_hes": "INTEGER",
        "victim_molotovs": "INTEGER",
        "victim_incendiaries": "INTEGER",
    },
    "rounds": {
        "round": "INTEGER",
        "start_tick": "INTEGER",
        "freeze_end_tick": "INTEGER",
        "end_tick": "INTEGER",
    },
}

WriteMatch = Callable[..., Path]


@pytest.fixture
def write_match(tmp_path: Path) -> WriteMatch:
    """write_match(grenades=[...], damage=[...], ticks=[...]) -> match directory.

    A row may leave out its last columns; they become NULL.
    """

    def write(schema_version: str = "2", **rows: list[tuple]) -> Path:
        con = duckdb.connect()
        for name, columns in COLUMNS.items():
            definition = ", ".join(f"{column} {kind}" for column, kind in columns.items())
            con.execute(f"CREATE TABLE {name} ({definition})")
            if rows.get(name):
                placeholders = ", ".join(["?"] * len(columns))
                full_rows = [row + (None,) * (len(columns) - len(row)) for row in rows[name]]
                con.executemany(f"INSERT INTO {name} VALUES ({placeholders})", full_rows)
            # KV_METADATA writes the same key-value pair the parser writes.
            con.execute(
                f"COPY {name} TO '{tmp_path / name}.parquet'"
                f" (FORMAT parquet, KV_METADATA {{schema_version: '{schema_version}'}})"
            )
        con.close()
        return tmp_path

    return write
