"""Database engine and the per-request session dependency."""

from collections.abc import Iterator
from functools import cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from api.config import get_settings


@cache
def get_engine() -> Engine:
    """One engine (and its connection pool) per process."""
    return create_engine(get_settings().database_url)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: a session that is closed when the request ends."""
    with Session(get_engine()) as session:
        yield session
