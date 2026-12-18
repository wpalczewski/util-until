"""FastAPI app: accept a demo, store it in S3, record it in Postgres and queue it for parsing."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from botocore.client import BaseClient
from botocore.exceptions import ClientError
from fastapi import Depends, FastAPI, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.config import Settings, get_settings
from api.db import get_session
from api.models import Match, MatchStatus
from api.parquet import read_parquet_rows
from api.schemas import (
    EventOut,
    GrenadeOut,
    MatchOut,
    PlayerOut,
    RoundDetailOut,
    RoundSummary,
    TickPlayerOut,
)
from api.storage import demo_key, ensure_bucket, get_s3_client
from api.streams import enqueue_parse, get_redis

ALLOWED_EXTENSION = ".dem"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Runs once at startup, before the first request.
    ensure_bucket(get_s3_client(), get_settings().s3_bucket)
    yield


app = FastAPI(title="CS2 Utility Lab API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
S3Dep = Annotated[BaseClient, Depends(get_s3_client)]
RedisDep = Annotated[Redis, Depends(get_redis)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Plain `def` (not `async def`): FastAPI runs it in a thread pool, so the blocking
# boto3, SQLAlchemy and redis calls do not stop other requests.
@app.post("/matches", status_code=status.HTTP_202_ACCEPTED)
def upload_match(
    file: UploadFile, session: SessionDep, settings: SettingsDep, s3: S3Dep, redis: RedisDep
) -> MatchOut:
    filename = file.filename or ""
    if not filename.lower().endswith(ALLOWED_EXTENSION):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"only {ALLOWED_EXTENSION} files are accepted"
        )
    # FastAPI has already received the whole file (spooled to disk), so size is known here.
    size = file.size or 0
    if size == 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "file is empty")
    if size > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, f"file is larger than {settings.max_upload_mb} MB"
        )

    match_id = uuid.uuid4()
    key = demo_key(match_id)
    # Order matters: file first, then the row, then the job. The worker may pick up
    # the job right after XADD, so the file and the row must already exist.
    s3.upload_fileobj(file.file, settings.s3_bucket, key)
    match = Match(
        id=match_id,
        filename=filename,
        size_bytes=size,
        demo_key=key,
        status=MatchStatus.UPLOADED,
    )
    session.add(match)
    session.commit()
    enqueue_parse(redis, match_id, key)
    return MatchOut.model_validate(match)


@app.get("/matches")
def list_matches(session: SessionDep) -> list[MatchOut]:
    rows = session.scalars(select(Match).order_by(Match.created_at.desc())).all()
    return [MatchOut.model_validate(row) for row in rows]


@app.get("/matches/{match_id}")
def get_match(match_id: uuid.UUID, session: SessionDep) -> MatchOut:
    match = session.get(Match, match_id)
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "match not found")
    return MatchOut.model_validate(match)


def _require_parsed_match(session: Session, match_id: uuid.UUID) -> Match:
    match = session.get(Match, match_id)
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "match not found")
    if match.status != MatchStatus.DONE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"match is not parsed yet (status: {match.status})",
        )
    return match


def _read_or_404(
    s3: BaseClient,
    bucket: str,
    match_id: uuid.UUID,
    table: str,
    *,
    columns: list[str] | None = None,
    round_number: int | None = None,
) -> list[dict]:
    try:
        return read_parquet_rows(
            s3, bucket, match_id, table, columns=columns, round_number=round_number
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "NoSuchKey":
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"missing {table} data") from exc
        raise


@app.get("/matches/{match_id}/rounds")
def list_rounds(
    match_id: uuid.UUID, session: SessionDep, settings: SettingsDep, s3: S3Dep
) -> list[RoundSummary]:
    _require_parsed_match(session, match_id)
    rows = _read_or_404(s3, settings.s3_bucket, match_id, "rounds")
    return [RoundSummary.model_validate(r) for r in rows]


@app.get("/matches/{match_id}/rounds/{round_number}")
def get_round_detail(
    match_id: uuid.UUID,
    round_number: int,
    session: SessionDep,
    settings: SettingsDep,
    s3: S3Dep,
) -> RoundDetailOut:
    _require_parsed_match(session, match_id)
    rounds = _read_or_404(s3, settings.s3_bucket, match_id, "rounds", round_number=round_number)
    if not rounds:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"round {round_number} not found")

    players = _read_or_404(s3, settings.s3_bucket, match_id, "players")
    grenades = _read_or_404(
        s3,
        settings.s3_bucket,
        match_id,
        "grenades",
        columns=[
            "grenade_id",
            "round",
            "grenade_type",
            "thrower_steamid",
            "thrower_name",
            "throw_tick",
            "throw_x",
            "throw_y",
            "throw_z",
            "detonate_tick",
            "detonate_x",
            "detonate_y",
            "detonate_z",
        ],
        round_number=round_number,
    )
    events = _read_or_404(
        s3,
        settings.s3_bucket,
        match_id,
        "events",
        columns=[
            "tick",
            "round",
            "event_type",
            "actor_steamid",
            "actor_name",
            "actor_x",
            "actor_y",
            "actor_z",
            "victim_steamid",
            "victim_name",
            "victim_x",
            "victim_y",
            "victim_z",
            "weapon",
            "headshot",
            "through_smoke",
            "attacker_blind",
            "assisted_flash",
            "bomb_site_id",
        ],
        round_number=round_number,
    )
    ticks = _read_or_404(
        s3,
        settings.s3_bucket,
        match_id,
        "ticks",
        columns=["tick", "steamid", "x", "y", "z", "yaw", "side", "is_alive", "health"],
        round_number=round_number,
    )
    return RoundDetailOut(
        match_id=match_id,
        round=round_number,
        players=[PlayerOut.model_validate(p) for p in players],
        grenades=[GrenadeOut.model_validate(g) for g in grenades],
        events=[EventOut.model_validate(e) for e in events],
        ticks=[TickPlayerOut.model_validate(t) for t in ticks],
    )
