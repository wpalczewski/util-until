"""Pydantic models: the shape of API responses (separate from the database models)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from api.models import MatchStatus


class MatchOut(BaseModel):
    # from_attributes: build the response straight from a SQLAlchemy Match object
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    size_bytes: int
    status: MatchStatus
    error: str | None
    created_at: datetime
    updated_at: datetime
