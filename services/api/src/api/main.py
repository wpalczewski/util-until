"""FastAPI app: accept a demo, store it in S3, record it in Postgres and queue it for parsing."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from botocore.client import BaseClient
from fastapi import Depends, FastAPI, HTTPException, UploadFile, status
from redis import Redis
from sqlalchemy.orm import Session

from api.config import Settings, get_settings
from api.db import get_session
from api.models import Match, MatchStatus
from api.schemas import MatchOut
from api.storage import demo_key, ensure_bucket, get_s3_client
from api.streams import enqueue_parse, get_redis

ALLOWED_EXTENSION = ".dem"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Runs once at startup, before the first request.
    ensure_bucket(get_s3_client(), get_settings().s3_bucket)
    yield


app = FastAPI(title="CS2 Utility Lab API", lifespan=lifespan)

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


@app.get("/matches/{match_id}")
def get_match(match_id: uuid.UUID, session: SessionDep) -> MatchOut:
    match = session.get(Match, match_id)
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "match not found")
    return MatchOut.model_validate(match)
