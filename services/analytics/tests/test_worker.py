"""Worker integration tests on the real Postgres, Redis and RustFS from docker compose.

Before running: docker compose up -d --wait, and the tables from services/api
(cd ../api && uv run alembic upgrade head). Each test uses its own stream and removes
the rows and S3 objects it created.
"""

import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import duckdb
import pytest
from botocore.exceptions import ClientError

from analytics.config import REPO_ROOT, Settings
from analytics.worker import BLOCK_MS, FILES, Worker, connect

WriteMatch = Callable[..., Path]  # the write_match fixture from conftest.py
REAL_MATCH = REPO_ROOT / "data/matches/vitality-vs-mouz-m1-mirage"  # from `uv run parse`


@pytest.fixture
def worker() -> Iterator[Worker]:
    test_worker = connect(Settings(), consumer="test-worker")
    # The API creates the bucket on start; in CI the API is not running.
    try:
        test_worker.s3.head_bucket(Bucket=test_worker.settings.s3_bucket)
    except ClientError:
        test_worker.s3.create_bucket(Bucket=test_worker.settings.s3_bucket)
    test_worker.stream = f"test-demo-parsed-{uuid.uuid4().hex[:8]}"
    test_worker.ensure_group()
    yield test_worker
    test_worker.redis.delete(test_worker.stream)
    test_worker.db.close()


@pytest.fixture
def parsed_match(worker: Worker) -> Iterator[Callable[[Path | None], str]]:
    """Does what the parser does: a done match row, its Parquet files in S3, a demo_parsed event.

    With None no files are uploaded (as if S3 lost them).
    """
    bucket = worker.settings.s3_bucket
    created: list[str] = []

    def create(match_dir: Path | None) -> str:
        match_id = str(uuid.uuid4())
        prefix = f"matches/{match_id}/"
        worker.db.execute(
            "INSERT INTO matches (id, filename, size_bytes, demo_key, status)"
            " VALUES (%s, 'test.dem', 1, %s, 'done')",
            (match_id, f"demos/{match_id}.dem"),
        )
        if match_dir is not None:
            for name in FILES:
                worker.s3.upload_file(
                    str(match_dir / f"{name}.parquet"), bucket, f"{prefix}{name}.parquet"
                )
        add_event(worker, match_id)
        created.append(match_id)
        return match_id

    yield create

    for match_id in created:
        for name in FILES:
            worker.s3.delete_object(Bucket=bucket, Key=f"matches/{match_id}/{name}.parquet")
        # ON DELETE CASCADE removes the match's metric rows too.
        worker.db.execute("DELETE FROM matches WHERE id = %s", (match_id,))


def add_event(worker: Worker, match_id: str) -> None:
    worker.redis.xadd(
        worker.stream,
        {"schema_version": "1", "match_id": match_id, "parquet_prefix": f"matches/{match_id}/"},
    )


def one_of_each_grenade(write_match: WriteMatch, schema_version: str = "2") -> Path:
    """A match with an HE (40 HP), a molotov (8 HP) and a flash, each hitting one enemy.

    The enemy then dies with a smoke and two flashes.
    """
    return write_match(
        schema_version,
        grenades=[
            (10, 1, "he", "1", 100, 200, None),
            (11, 1, "molotov", "1", 300, 400, 700),
            (12, 1, "flash", "1", 800, 900, None),
        ],
        damage=[(200, 1, "1", "3", "hegrenade", 40), (450, 1, "1", "3", "inferno", 8)],
        flash_blinds=[(12, 900, 1, "3", 2.5)],
        events=[(950, 1, "kill", "3", None, False, "ak47", 1, 2, 0, 0, 0)],
        rounds=[(1, 0, 50, 1000)],
        ticks=[(0, 1, "1", "T", True), (0, 1, "3", "CT", True)],
    )


def he_rows(worker: Worker, match_id: str) -> list[tuple]:
    return worker.db.execute(
        "SELECT grenade_id, enemy_health FROM he_damage WHERE match_id = %s ORDER BY grenade_id",
        (match_id,),
    ).fetchall()


def fire_rows(worker: Worker, match_id: str) -> list[tuple]:
    return worker.db.execute(
        "SELECT grenade_id, enemy_health FROM fire_damage WHERE match_id = %s ORDER BY grenade_id",
        (match_id,),
    ).fetchall()


def flash_rows(worker: Worker, match_id: str) -> list[tuple]:
    return worker.db.execute(
        "SELECT grenade_id, enemies_blinded, enemy_duration_sum FROM flash_effects"
        " WHERE match_id = %s ORDER BY grenade_id",
        (match_id,),
    ).fetchall()


def unused_rows(worker: Worker, match_id: str) -> list[tuple]:
    return worker.db.execute(
        "SELECT round, victim_steamid, side, smokes, flashes FROM unused_grenades"
        " WHERE match_id = %s",
        (match_id,),
    ).fetchall()


def pending(worker: Worker) -> int:
    """Events delivered but not acknowledged."""
    return worker.redis.xpending(worker.stream, worker.group)["pending"]


def test_event_stores_metrics_and_is_acknowledged(
    worker: Worker, parsed_match: Callable, write_match: WriteMatch
) -> None:
    match_id = parsed_match(one_of_each_grenade(write_match))

    assert worker.run_once(block_ms=100)

    assert he_rows(worker, match_id) == [(10, 40)]
    assert fire_rows(worker, match_id) == [(11, 8)]
    assert flash_rows(worker, match_id) == [(12, 1, 2.5)]
    assert unused_rows(worker, match_id) == [(1, "3", "CT", 1, 2)]
    assert pending(worker) == 0


def test_repeated_event_replaces_rows_instead_of_adding(
    worker: Worker, parsed_match: Callable, write_match: WriteMatch
) -> None:
    match_id = parsed_match(one_of_each_grenade(write_match))
    add_event(worker, match_id)  # at-least-once delivery: the same match twice

    assert worker.run_once(block_ms=100)
    assert worker.run_once(block_ms=100)

    assert he_rows(worker, match_id) == [(10, 40)]
    assert fire_rows(worker, match_id) == [(11, 8)]
    assert flash_rows(worker, match_id) == [(12, 1, 2.5)]
    assert unused_rows(worker, match_id) == [(1, "3", "CT", 1, 2)]


def test_old_contract_version_is_acknowledged_without_rows(
    worker: Worker, parsed_match: Callable, write_match: WriteMatch
) -> None:
    match_id = parsed_match(one_of_each_grenade(write_match, schema_version="1"))

    assert worker.run_once(block_ms=100)

    assert he_rows(worker, match_id) == []
    assert fire_rows(worker, match_id) == []
    assert flash_rows(worker, match_id) == []
    assert unused_rows(worker, match_id) == []
    assert pending(worker) == 0


def test_error_leaves_the_event_pending_for_a_retry(worker: Worker, parsed_match: Callable) -> None:
    match_id = parsed_match(None)  # files missing in S3

    assert worker.run_once(block_ms=100)

    assert he_rows(worker, match_id) == []
    assert fire_rows(worker, match_id) == []
    assert flash_rows(worker, match_id) == []
    assert unused_rows(worker, match_id) == []
    assert pending(worker) == 1


def test_gives_up_after_max_deliveries(worker: Worker, parsed_match: Callable) -> None:
    worker.settings = worker.settings.model_copy(
        update={"analytics_claim_idle_seconds": 0, "analytics_max_deliveries": 1}
    )
    parsed_match(None)

    assert worker.run_once(block_ms=100)  # delivery 1: error, stays pending
    assert worker.run_once(block_ms=100)  # delivery 2 > max 1: acknowledged

    assert pending(worker) == 0


def test_no_event_returns_false(worker: Worker) -> None:
    assert worker.run_once(block_ms=100) is False


def test_redis_socket_outlives_the_blocking_read(worker: Worker) -> None:
    # Otherwise an idle worker crashes with TimeoutError while waiting for an event.
    timeout = worker.redis.connection_pool.connection_kwargs["socket_timeout"]
    assert timeout > BLOCK_MS / 1000


@pytest.mark.skipif(not REAL_MATCH.exists(), reason=f"parsed match not found: {REAL_MATCH}")
def test_real_match_he_damage_adds_up_to_explosion_hits(
    worker: Worker, parsed_match: Callable
) -> None:
    match_id = parsed_match(REAL_MATCH)

    assert worker.run_once(block_ms=100)

    con = duckdb.connect()
    files = {name: str(REAL_MATCH / f"{name}.parquet") for name in FILES}
    [(hes,)] = con.execute(
        "SELECT count(*) FROM read_parquet(?) WHERE grenade_type = 'he'", [files["grenades"]]
    ).fetchall()
    # Every hegrenade hit in the detonate tick of the attacker's HE, straight from the files.
    [(explosion_hp,)] = con.execute(
        """SELECT sum(d.dmg_health) FROM read_parquet(?) d
           WHERE d.weapon = 'hegrenade' AND EXISTS (
               SELECT 1 FROM read_parquet(?) g WHERE g.grenade_type = 'he'
               AND g.thrower_steamid = d.attacker_steamid AND g.detonate_tick = d.tick)""",
        [files["damage"], files["grenades"]],
    ).fetchall()
    [(rows, stored_hp)] = worker.db.execute(
        "SELECT count(*), sum(enemy_health + team_health + self_health)"
        " FROM he_damage WHERE match_id = %s",
        (match_id,),
    ).fetchall()
    assert (rows, stored_hp) == (hes, explosion_hp)


@pytest.mark.skipif(not REAL_MATCH.exists(), reason=f"parsed match not found: {REAL_MATCH}")
def test_real_match_fire_damage_adds_up_to_inferno_hits(
    worker: Worker, parsed_match: Callable
) -> None:
    match_id = parsed_match(REAL_MATCH)

    assert worker.run_once(block_ms=100)

    con = duckdb.connect()
    [(fires,)] = con.execute(
        "SELECT count(*) FROM read_parquet(?) WHERE grenade_type IN ('molotov', 'incendiary')",
        [str(REAL_MATCH / "grenades.parquet")],
    ).fetchall()
    # No fires overlap in this demo and every hit is inside one, so all inferno damage is stored.
    [(inferno_hp,)] = con.execute(
        "SELECT sum(dmg_health) FROM read_parquet(?) WHERE weapon = 'inferno'",
        [str(REAL_MATCH / "damage.parquet")],
    ).fetchall()
    [(rows, stored_hp)] = worker.db.execute(
        "SELECT count(*), sum(enemy_health + team_health + self_health)"
        " FROM fire_damage WHERE match_id = %s",
        (match_id,),
    ).fetchall()
    assert (rows, stored_hp) == (fires, inferno_hp)


@pytest.mark.skipif(not REAL_MATCH.exists(), reason=f"parsed match not found: {REAL_MATCH}")
def test_real_match_flash_effects(worker: Worker, parsed_match: Callable) -> None:
    match_id = parsed_match(REAL_MATCH)

    assert worker.run_once(block_ms=100)

    con = duckdb.connect()
    [(flashes,)] = con.execute(
        "SELECT count(*) FROM read_parquet(?) WHERE grenade_type = 'flash'",
        [str(REAL_MATCH / "grenades.parquet")],
    ).fetchall()
    [(flash_assists,)] = con.execute(
        "SELECT count(*) FROM read_parquet(?) WHERE assisted_flash",
        [str(REAL_MATCH / "events.parquet")],
    ).fetchall()
    [(rows, assisted_kills, ambiguous)] = worker.db.execute(
        "SELECT count(*), sum(assisted_kills), count(*) FILTER (WHERE ambiguous)"
        " FROM flash_effects WHERE match_id = %s",
        (match_id,),
    ).fetchall()
    # Every flash assist finds its flash; two flashes of this demo detonate in one tick.
    assert (rows, assisted_kills, ambiguous) == (flashes, flash_assists, 2)


@pytest.mark.skipif(not REAL_MATCH.exists(), reason=f"parsed match not found: {REAL_MATCH}")
def test_real_match_unused_grenades(worker: Worker, parsed_match: Callable) -> None:
    match_id = parsed_match(REAL_MATCH)

    assert worker.run_once(block_ms=100)

    # This demo has no deaths to leave out, so all of them are stored with all their grenades.
    expected = duckdb.execute(
        """SELECT count(*), sum(victim_smokes), sum(victim_flashes), sum(victim_hes),
                  sum(victim_molotovs), sum(victim_incendiaries)
           FROM read_parquet(?) WHERE event_type = 'kill'""",
        [str(REAL_MATCH / "events.parquet")],
    ).fetchall()
    stored = worker.db.execute(
        "SELECT count(*), sum(smokes), sum(flashes), sum(hes), sum(molotovs), sum(incendiaries)"
        " FROM unused_grenades WHERE match_id = %s",
        (match_id,),
    ).fetchall()
    assert stored == expected
