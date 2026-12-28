"""Analytics worker: events from the Redis stream `demo_parsed` -> metrics in Postgres.

Message format: contracts/messages/demo_parsed.schema.json. Run: `uv run worker`.

The stream works like `parse` in services/parser-py/src/parser_py/worker.py, but this worker reads
it in its own consumer group `analytics`: every group keeps its own read position and pending list,
so more groups can read the same `demo_parsed` events later without disturbing each other.
Delivery is "at least once", so results of a match are replaced, never appended.
"""

import json
import logging
import os
import socket
import tempfile
from dataclasses import dataclass
from pathlib import Path

import boto3
import duckdb
import psycopg
from botocore.client import BaseClient, Config
from redis import Redis, ResponseError

from analytics.config import Settings
from analytics.fire_damage import COLUMNS as FIRE_DAMAGE_COLUMNS
from analytics.fire_damage import fire_damage
from analytics.flash_effects import COLUMNS as FLASH_EFFECTS_COLUMNS
from analytics.flash_effects import flash_effects
from analytics.he_damage import COLUMNS as HE_DAMAGE_COLUMNS
from analytics.he_damage import he_damage
from analytics.unused_grenades import COLUMNS as UNUSED_GRENADES_COLUMNS
from analytics.unused_grenades import unused_grenades

STREAM = "demo_parsed"
GROUP = "analytics"
# The Parquet contract version this worker understands (contracts/CHANGELOG.md).
SCHEMA_VERSION = "2"
# Parquet files of a match the metrics read; the views have the same names.
FILES = ("grenades", "damage", "ticks", "flash_blinds", "events", "rounds")
# How long one XREADGROUP waits for a new event before the loop checks abandoned ones again.
BLOCK_MS = 5000

log = logging.getLogger("analytics.worker")


class UnsupportedSchemaError(Exception):
    """The match was parsed with another contract version; it has to be parsed again."""


class JsonFormatter(logging.Formatter):
    """One JSON object per line; fields passed as extra={"context": {...}} are merged in."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        entry |= getattr(record, "context", {})
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def load_match(con: duckdb.DuckDBPyConnection, match_dir: Path) -> None:
    """Create one DuckDB view per Parquet file, after checking its schema_version, and `sides`."""
    for name in FILES:
        path = match_dir / f"{name}.parquet"
        # The parser writes the version into the file's key-value metadata (contracts/AGENTS.md).
        row = con.execute(
            "SELECT decode(value) FROM parquet_kv_metadata(?) WHERE decode(key) = 'schema_version'",
            [str(path)],
        ).fetchone()
        version = row[0] if row else None
        if version != SCHEMA_VERSION:
            raise UnsupportedSchemaError(
                f"{name}.parquet has schema_version {version!r}, expected {SCHEMA_VERSION!r}"
            )
        # A view only remembers the query; DuckDB reads the file when a metric uses it.
        # The path cannot be a query parameter in a view, so it is quoted into the SQL.
        quoted = str(path).replace("'", "''")
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{quoted}')")
    # A player's side does not change within a round (checked on our demos), so one per round.
    con.execute(
        "CREATE VIEW sides AS"
        " SELECT round, steamid, max(side) AS side FROM ticks GROUP BY round, steamid"
    )


@dataclass
class Worker:
    settings: Settings
    redis: Redis
    s3: BaseClient
    db: psycopg.Connection
    consumer: str
    stream: str = STREAM
    group: str = GROUP

    def ensure_group(self) -> None:
        """Create the consumer group (and the stream) once; id "0" = also events added before."""
        try:
            self.redis.xgroup_create(self.stream, self.group, id="0", mkstream=True)
        except ResponseError as error:
            if "BUSYGROUP" not in str(error):  # BUSYGROUP: the group already exists
                raise

    def next_event(self, block_ms: int) -> tuple[str, dict[str, str]] | None:
        # 1. An event some worker took but never acknowledged (it died or hit an error).
        _, claimed, _ = self.redis.xautoclaim(
            self.stream,
            self.group,
            self.consumer,
            min_idle_time=self.settings.analytics_claim_idle_seconds * 1000,
            count=1,
        )
        if claimed:
            return claimed[0]
        # 2. A new event (">" = never delivered to anyone in this group); waits up to block_ms.
        response = self.redis.xreadgroup(
            self.group, self.consumer, {self.stream: ">"}, count=1, block=block_ms
        )
        if not response:
            return None
        [(_stream, [event])] = response
        return event

    def run_once(self, block_ms: int = BLOCK_MS) -> bool:
        """Handle at most one event; False when none arrived within block_ms."""
        event = self.next_event(block_ms)
        if event is None:
            return False
        entry_id, fields = event
        self.handle(entry_id, fields)
        return True

    def handle(self, entry_id: str, fields: dict[str, str]) -> None:
        match_id = fields["match_id"]
        context = {"match_id": match_id, "entry_id": entry_id}

        deliveries = self.delivery_count(entry_id)
        if deliveries > self.settings.analytics_max_deliveries:
            self.redis.xack(self.stream, self.group, entry_id)
            log.error(
                f"gave up after {self.settings.analytics_max_deliveries} attempts",
                extra={"context": context},
            )
            return

        log.info("computing metrics", extra={"context": context | {"delivery": deliveries}})
        try:
            self.process(match_id, fields["parquet_prefix"])
        except UnsupportedSchemaError as error:
            # Old files stay old: retrying will not help, the match must be parsed again.
            log.error(str(error), extra={"context": context})
        except Exception:
            # Most likely S3 or Postgres was unavailable. The event stays pending without XACK,
            # so it is retried after analytics_claim_idle_seconds, at most max_deliveries times.
            log.exception("failed, will retry", extra={"context": context})
            return
        else:
            log.info("done", extra={"context": context})
        self.redis.xack(self.stream, self.group, entry_id)

    def process(self, match_id: str, prefix: str) -> None:
        """Download the match's Parquet files, compute the metrics, replace them in Postgres."""
        with tempfile.TemporaryDirectory() as tmp:
            match_dir = Path(tmp)
            for name in FILES:
                self.s3.download_file(
                    self.settings.s3_bucket,
                    f"{prefix}{name}.parquet",
                    str(match_dir / f"{name}.parquet"),
                )
            with duckdb.connect() as con:  # in memory: the files are the only data
                load_match(con, match_dir)
                he_rows = he_damage(con)
                fire_rows = fire_damage(con)
                flash_rows = flash_effects(con)
                unused_rows = unused_grenades(con)
        # One transaction for all metrics: readers never see a half-written match.
        with self.db.transaction():
            self.replace_rows("he_damage", HE_DAMAGE_COLUMNS, match_id, he_rows)
            self.replace_rows("fire_damage", FIRE_DAMAGE_COLUMNS, match_id, fire_rows)
            self.replace_rows("flash_effects", FLASH_EFFECTS_COLUMNS, match_id, flash_rows)
            self.replace_rows("unused_grenades", UNUSED_GRENADES_COLUMNS, match_id, unused_rows)

    def replace_rows(
        self, table: str, columns: tuple[str, ...], match_id: str, rows: list[tuple]
    ) -> None:
        """Delete the match's rows and insert the new ones, so a repeated event adds nothing."""
        # The tables belong to services/api (Alembic migrations); the worker only writes them.
        # Table and column names come from our constants, never from the message.
        names = ", ".join(("match_id", *columns))
        placeholders = ", ".join(["%s"] * (len(columns) + 1))
        with self.db.cursor() as cursor:
            cursor.execute(f"DELETE FROM {table} WHERE match_id = %s", (match_id,))
            cursor.executemany(
                f"INSERT INTO {table} ({names}) VALUES ({placeholders})",
                [(match_id, *row) for row in rows],
            )

    def delivery_count(self, entry_id: str) -> int:
        """How many times the group has delivered this event (1 on the first try)."""
        [pending] = self.redis.xpending_range(
            self.stream, self.group, min=entry_id, max=entry_id, count=1
        )
        return pending["times_delivered"]


def connect(settings: Settings, consumer: str) -> Worker:
    s3 = boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name="us-east-1",  # RustFS ignores it, boto3 requires one
        config=Config(s3={"addressing_style": "path"}),
    )
    return Worker(
        settings=settings,
        # redis-py cuts off any reply slower than 5 s by default; XREADGROUP BLOCK waits
        # on purpose, so the socket timeout must be longer than the block time.
        redis=Redis.from_url(
            settings.redis_url, decode_responses=True, socket_timeout=BLOCK_MS / 1000 + 5
        ),
        s3=s3,
        # autocommit outside of save(), which opens its own transaction
        db=psycopg.connect(settings.postgres_url, autocommit=True),
        consumer=consumer,
    )


def main() -> int:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])

    # Unique per process, so a restarted worker never mistakes old events for its own.
    consumer = f"{socket.gethostname()}-{os.getpid()}"
    worker = connect(Settings(), consumer)
    worker.ensure_group()
    log.info("worker started", extra={"context": {"consumer": consumer}})
    try:
        while True:
            worker.run_once()
    except KeyboardInterrupt:
        log.info("worker stopped", extra={"context": {"consumer": consumer}})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
