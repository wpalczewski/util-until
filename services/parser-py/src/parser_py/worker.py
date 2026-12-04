"""Parser worker: jobs from the Redis stream `parse` -> Parquet in S3 -> event `demo_parsed`.

Message formats: contracts/messages/. Run: `uv run worker`.

Redis Streams in short: the API appends jobs with XADD. Workers read them as members of one
consumer group, so every job goes to exactly one worker. A delivered job stays on the group's
pending list until the worker acknowledges it (XACK); a job left there too long belongs to a worker
that died, and another worker takes it over with XAUTOCLAIM. Delivery is therefore "at least once":
the same match can be processed twice, so every step here may safely run again.
"""

import json
import logging
import os
import socket
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import boto3
import psycopg
from botocore.client import BaseClient, Config
from redis import Redis, ResponseError

from parser_py.config import Settings
from parser_py.pipeline import UnsupportedMapError, parse_demo

PARSE_STREAM = "parse"
PARSED_STREAM = "demo_parsed"
GROUP = "parsers"
MESSAGE_SCHEMA_VERSION = "1"
# How long one XREADGROUP waits for a new job before the loop checks abandoned jobs again.
BLOCK_MS = 5000

log = logging.getLogger("parser_py.worker")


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


def is_parser_panic(error: BaseException) -> bool:
    """demoparser2 is Rust; a Rust panic reaches Python as pyo3's PanicException.

    It derives from BaseException (not Exception), and its module (pyo3_runtime) exists only
    after the first panic, so it cannot be imported up front: we recognise it by class name.
    """
    return type(error).__name__ == "PanicException"


def is_demo_error(error: BaseException) -> bool:
    """The demo itself is unreadable: a parser panic or demoparser2's own error.

    demoparser2 reports e.g. a file that is not a demo as `DemoParser.Exception: UnknownFile`;
    that class is not exported either, so we recognise it by its module name.
    """
    return is_parser_panic(error) or type(error).__module__ == "DemoParser"


def describe_error(error: BaseException) -> str:
    """Short reason stored in matches.error and shown to the user."""
    if isinstance(error, UnsupportedMapError):
        return str(error)
    if is_demo_error(error):
        return f"demo file is corrupted or not a CS2 demo ({error})"
    return f"internal error: {type(error).__name__}: {error}"


@dataclass
class Worker:
    settings: Settings
    redis: Redis
    s3: BaseClient
    db: psycopg.Connection
    consumer: str
    parse: Callable[[Path, Path], object] = parse_demo
    parse_stream: str = PARSE_STREAM
    parsed_stream: str = PARSED_STREAM
    group: str = GROUP

    def ensure_group(self) -> None:
        """Create the consumer group (and the stream) once; id "0" = also jobs added before."""
        try:
            self.redis.xgroup_create(self.parse_stream, self.group, id="0", mkstream=True)
        except ResponseError as error:
            if "BUSYGROUP" not in str(error):  # BUSYGROUP: the group already exists
                raise

    def next_job(self, block_ms: int) -> tuple[str, dict[str, str]] | None:
        # 1. A job some worker took but never acknowledged (it probably died).
        _, claimed, _ = self.redis.xautoclaim(
            self.parse_stream,
            self.group,
            self.consumer,
            min_idle_time=self.settings.worker_claim_idle_seconds * 1000,
            count=1,
        )
        if claimed:
            return claimed[0]
        # 2. A new job (">" = never delivered to anyone in this group); waits up to block_ms.
        response = self.redis.xreadgroup(
            self.group, self.consumer, {self.parse_stream: ">"}, count=1, block=block_ms
        )
        if not response:
            return None
        [(_stream, [job])] = response
        return job

    def run_once(self, block_ms: int = BLOCK_MS) -> bool:
        """Handle at most one job; False when none arrived within block_ms."""
        job = self.next_job(block_ms)
        if job is None:
            return False
        entry_id, fields = job
        self.handle(entry_id, fields)
        return True

    def handle(self, entry_id: str, fields: dict[str, str]) -> None:
        match_id = fields["match_id"]
        context = {"match_id": match_id, "entry_id": entry_id}

        deliveries = self.delivery_count(entry_id)
        if deliveries > self.settings.worker_max_deliveries:
            reason = f"gave up after {self.settings.worker_max_deliveries} attempts"
            self.set_status(match_id, "failed", reason)
            self.redis.xack(self.parse_stream, self.group, entry_id)
            log.error(reason, extra={"context": context})
            return

        log.info("parsing", extra={"context": context | {"delivery": deliveries}})
        self.set_status(match_id, "parsing")
        try:
            prefix = self.process(match_id, fields["demo_key"])
        except BaseException as error:
            # Let Ctrl+C and sys.exit stop the worker; the job stays pending and is retried.
            if not isinstance(error, Exception) and not is_parser_panic(error):
                raise
            # A broken demo stays broken: mark it failed and acknowledge, do not retry.
            self.set_status(match_id, "failed", describe_error(error))
            log.exception("failed", extra={"context": context})
        else:
            # Order matters: status, then the event, then XACK. If we die in between,
            # the job is retried and these steps simply run again.
            self.set_status(match_id, "done")
            self.redis.xadd(
                self.parsed_stream,
                {
                    "schema_version": MESSAGE_SCHEMA_VERSION,
                    "match_id": match_id,
                    "parquet_prefix": prefix,
                },
            )
            log.info("done", extra={"context": context})
        self.redis.xack(self.parse_stream, self.group, entry_id)

    def process(self, match_id: str, demo_key: str) -> str:
        """Download the demo, parse it, upload the Parquet files; returns their S3 prefix."""
        bucket = self.settings.s3_bucket
        prefix = f"matches/{match_id}/"
        with tempfile.TemporaryDirectory() as tmp:
            demo_path = Path(tmp) / "demo.dem"
            out_dir = Path(tmp) / "out"
            self.s3.download_file(bucket, demo_key, str(demo_path))
            self.parse(demo_path, out_dir)
            for file in sorted(out_dir.glob("*.parquet")):
                self.s3.upload_file(str(file), bucket, prefix + file.name)
        return prefix

    def delivery_count(self, entry_id: str) -> int:
        """How many times the group has delivered this job (1 on the first try)."""
        [pending] = self.redis.xpending_range(
            self.parse_stream, self.group, min=entry_id, max=entry_id, count=1
        )
        return pending["times_delivered"]

    def set_status(self, match_id: str, status: str, error: str | None = None) -> None:
        # The table belongs to services/api (Alembic migrations); the worker only updates it.
        self.db.execute(
            "UPDATE matches SET status = %s, error = %s, updated_at = now() WHERE id = %s",
            (status, error, match_id),
        )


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
        # redis-py 8 cuts off any reply slower than 5 s by default; XREADGROUP BLOCK waits
        # on purpose, so the socket timeout must be longer than the block time.
        redis=Redis.from_url(
            settings.redis_url, decode_responses=True, socket_timeout=BLOCK_MS / 1000 + 5
        ),
        s3=s3,
        # autocommit: every UPDATE is saved at once, no explicit transactions needed
        db=psycopg.connect(settings.postgres_url, autocommit=True),
        consumer=consumer,
    )


def main() -> int:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])

    # Unique per process, so a restarted worker never mistakes old jobs for its own.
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
