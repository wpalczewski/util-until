"""Worker integration tests on the real Postgres, Redis and RustFS from docker compose.

Before running: docker compose up -d --wait, and the matches table from services/api
(cd ../api && uv run alembic upgrade head). Each test uses its own streams and removes
the rows and S3 objects it created.
"""

import json
import os
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import polars as pl
import pytest
from botocore.exceptions import ClientError

from parser_py.config import REPO_ROOT, Settings
from parser_py.worker import BLOCK_MS, Worker, connect

REAL_DEMO = Path(
    os.environ.get("DEMO_PATH", REPO_ROOT / "data/demos/vitality-vs-mouz-m1-mirage.dem")
)
# Two kinds of broken files: demoparser2 rejects the first with its own error (UnknownFile)
# and panics on the second (Rust panic -> PanicException).
NOT_A_DEMO = b"this is not a demo"
TOO_SHORT = b"garbage"


def fake_parse(demo_path: Path, match_dir: Path) -> None:
    """Stands in for parse_demo where no real demo is available (CI)."""
    match_dir.mkdir(parents=True)
    for name in ("rounds", "events"):
        pl.DataFrame({"x": [1]}).write_parquet(match_dir / f"{name}.parquet")


@pytest.fixture
def worker() -> Iterator[Worker]:
    test_worker = connect(Settings(), consumer="test-worker")
    # The API creates the bucket on start; in CI the API is not running.
    try:
        test_worker.s3.head_bucket(Bucket=test_worker.settings.s3_bucket)
    except ClientError:
        test_worker.s3.create_bucket(Bucket=test_worker.settings.s3_bucket)
    suffix = uuid.uuid4().hex[:8]
    test_worker.parse_stream = f"test-parse-{suffix}"
    test_worker.parsed_stream = f"test-demo-parsed-{suffix}"
    test_worker.ensure_group()
    yield test_worker
    test_worker.redis.delete(test_worker.parse_stream, test_worker.parsed_stream)
    test_worker.db.close()


@pytest.fixture
def new_match(worker: Worker) -> Iterator[Callable[..., str]]:
    """Does what the API does on upload: S3 object, row with status uploaded, parse job."""
    bucket = worker.settings.s3_bucket
    created: list[str] = []

    def create(demo: bytes | Path) -> str:
        match_id = str(uuid.uuid4())
        key = f"demos/{match_id}.dem"
        if isinstance(demo, Path):
            worker.s3.upload_file(str(demo), bucket, key)
            size = demo.stat().st_size
        else:
            worker.s3.put_object(Bucket=bucket, Key=key, Body=demo)
            size = len(demo)
        worker.db.execute(
            "INSERT INTO matches (id, filename, size_bytes, demo_key, status)"
            " VALUES (%s, 'test.dem', %s, %s, 'uploaded')",
            (match_id, size, key),
        )
        worker.redis.xadd(
            worker.parse_stream, {"schema_version": "1", "match_id": match_id, "demo_key": key}
        )
        created.append(match_id)
        return match_id

    yield create

    for match_id in created:
        worker.s3.delete_object(Bucket=bucket, Key=f"demos/{match_id}.dem")
        for key in s3_keys(worker, f"matches/{match_id}/"):
            worker.s3.delete_object(Bucket=bucket, Key=key)
        worker.db.execute("DELETE FROM matches WHERE id = %s", (match_id,))


def s3_keys(worker: Worker, prefix: str) -> list[str]:
    listing = worker.s3.list_objects_v2(Bucket=worker.settings.s3_bucket, Prefix=prefix)
    return sorted(item["Key"] for item in listing.get("Contents", []))


def status(worker: Worker, match_id: str) -> tuple[str, str | None]:
    return worker.db.execute(
        "SELECT status, error FROM matches WHERE id = %s", (match_id,)
    ).fetchone()


def pending(worker: Worker) -> int:
    """Jobs delivered but not acknowledged."""
    return worker.redis.xpending(worker.parse_stream, worker.group)["pending"]


def crash_while_holding_job(worker: Worker) -> None:
    """Another consumer takes the next job and never acknowledges it, like a dead worker."""
    worker.redis.xreadgroup(worker.group, "crashed-worker", {worker.parse_stream: ">"}, count=1)


def test_job_ends_done_with_parquet_in_s3_and_demo_parsed(
    worker: Worker, new_match: Callable[..., str]
) -> None:
    worker.parse = fake_parse
    match_id = new_match(b"demo bytes")

    assert worker.run_once(block_ms=100)

    assert status(worker, match_id) == ("done", None)
    assert s3_keys(worker, f"matches/{match_id}/") == [
        f"matches/{match_id}/events.parquet",
        f"matches/{match_id}/rounds.parquet",
    ]
    [(_, message)] = worker.redis.xrange(worker.parsed_stream)
    assert message == {
        "schema_version": "1",
        "match_id": match_id,
        "parquet_prefix": f"matches/{match_id}/",
    }
    assert pending(worker) == 0


def test_demo_parsed_message_matches_contract(
    worker: Worker, new_match: Callable[..., str]
) -> None:
    schema = json.loads((REPO_ROOT / "contracts/messages/demo_parsed.schema.json").read_text())
    worker.parse = fake_parse
    new_match(b"demo bytes")

    worker.run_once(block_ms=100)

    [(_, message)] = worker.redis.xrange(worker.parsed_stream)
    assert set(message) == set(schema["properties"])
    assert message["schema_version"] == schema["properties"]["schema_version"]["const"]


def test_corrupt_demo_fails_and_worker_takes_the_next_job(
    worker: Worker, new_match: Callable[..., str]
) -> None:
    first = new_match(NOT_A_DEMO)
    second = new_match(TOO_SHORT)

    assert worker.run_once(block_ms=100)
    assert worker.run_once(block_ms=100)

    for match_id in (first, second):
        state, error = status(worker, match_id)
        assert state == "failed"
        assert error.startswith("demo file is corrupted or not a CS2 demo")
    assert pending(worker) == 0
    assert worker.redis.xlen(worker.parsed_stream) == 0


def test_no_job_returns_false(worker: Worker) -> None:
    assert worker.run_once(block_ms=100) is False


def test_redis_socket_outlives_the_blocking_read(worker: Worker) -> None:
    # Otherwise an idle worker crashes with TimeoutError while waiting for a job.
    timeout = worker.redis.connection_pool.connection_kwargs["socket_timeout"]
    assert timeout > BLOCK_MS / 1000


def test_job_abandoned_by_a_dead_worker_is_taken_over(
    worker: Worker, new_match: Callable[..., str]
) -> None:
    worker.parse = fake_parse
    worker.settings = worker.settings.model_copy(update={"worker_claim_idle_seconds": 0})
    match_id = new_match(b"demo bytes")
    crash_while_holding_job(worker)

    assert worker.run_once(block_ms=100)

    assert status(worker, match_id) == ("done", None)
    assert pending(worker) == 0


def test_gives_up_after_max_deliveries(worker: Worker, new_match: Callable[..., str]) -> None:
    worker.parse = fake_parse
    worker.settings = worker.settings.model_copy(
        update={"worker_claim_idle_seconds": 0, "worker_max_deliveries": 1}
    )
    match_id = new_match(b"demo bytes")
    crash_while_holding_job(worker)  # delivery 1

    assert worker.run_once(block_ms=100)  # delivery 2 > max 1

    assert status(worker, match_id) == ("failed", "gave up after 1 attempts")
    assert pending(worker) == 0
    assert worker.redis.xlen(worker.parsed_stream) == 0


@pytest.mark.skipif(not REAL_DEMO.exists(), reason=f"demo not found: {REAL_DEMO}")
def test_real_demo_end_to_end(worker: Worker, new_match: Callable[..., str]) -> None:
    match_id = new_match(REAL_DEMO)

    assert worker.run_once(block_ms=100)

    assert status(worker, match_id) == ("done", None)
    prefix = f"matches/{match_id}/"
    assert [key.removeprefix(prefix) for key in s3_keys(worker, prefix)] == [
        "damage.parquet",
        "economy.parquet",
        "events.parquet",
        "flash_blinds.parquet",
        "grenade_paths.parquet",
        "grenades.parquet",
        "players.parquet",
        "rounds.parquet",
        "ticks.parquet",
    ]
