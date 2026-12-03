"""SQLAlchemy models (database tables). API response shapes live in schemas.py."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import BigInteger, CheckConstraint, DateTime, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class MatchStatus(StrEnum):
    UPLOADED = "uploaded"
    PARSING = "parsing"
    DONE = "done"
    FAILED = "failed"


class Match(Base):
    """One uploaded demo and the state of its processing."""

    __tablename__ = "matches"
    # A plain string column plus a CHECK is easier to extend in a migration than a Postgres ENUM.
    __table_args__ = (
        CheckConstraint(
            "status IN ('uploaded', 'parsing', 'done', 'failed')", name="matches_status_check"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    demo_key: Mapped[str] = mapped_column(String(255))  # object key of the raw demo in S3
    status: Mapped[str] = mapped_column(String(16), default=MatchStatus.UPLOADED)
    error: Mapped[str | None]  # readable reason when status is failed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
