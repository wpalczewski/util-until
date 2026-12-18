"""Integration tests run against the real Postgres, Redis and RustFS from docker compose.

Before running: docker compose up -d --wait, then uv run alembic upgrade head.
Each test removes what it created (row, S3 object, stream entry).
"""

import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.config import get_settings
from api.db import get_engine
from api.main import app
from api.models import Match
from api.storage import get_s3_client
from api.streams import PARSE_STREAM, get_redis


@pytest.fixture
def client() -> Iterator[TestClient]:
    # The `with` block runs the app's lifespan (bucket creation) like a real server start.
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def created_matches() -> Iterator[list[uuid.UUID]]:
    """Tests append ids of matches they created; everything is deleted afterwards."""
    match_ids: list[uuid.UUID] = []
    yield match_ids

    redis = get_redis()
    s3 = get_s3_client()
    bucket = get_settings().s3_bucket
    with Session(get_engine()) as session:
        for match_id in match_ids:
            match = session.get(Match, match_id)
            if match is not None:
                s3.delete_object(Bucket=bucket, Key=match.demo_key)
                session.delete(match)
            # Parquet files the tests (or a worker) put under matches/{id}/.
            listing = s3.list_objects_v2(Bucket=bucket, Prefix=f"matches/{match_id}/")
            for item in listing.get("Contents", []):
                s3.delete_object(Bucket=bucket, Key=item["Key"])
            for entry_id, fields in redis.xrange(PARSE_STREAM):
                if fields.get("match_id") == str(match_id):
                    redis.xdel(PARSE_STREAM, entry_id)
        session.commit()
