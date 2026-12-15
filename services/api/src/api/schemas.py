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


class RoundSummary(BaseModel):
    round: int
    start_tick: int
    freeze_end_tick: int | None
    end_tick: int
    official_end_tick: int | None
    winner: str | None
    reason: str | None


class PlayerOut(BaseModel):
    steamid: str
    name: str
    team_name: str | None
    first_side: str | None


class GrenadeOut(BaseModel):
    grenade_id: int
    round: int | None
    grenade_type: str
    thrower_steamid: str
    thrower_name: str
    throw_tick: int
    throw_x: float | None
    throw_y: float | None
    throw_z: float | None
    detonate_tick: int | None
    detonate_x: float | None
    detonate_y: float | None
    detonate_z: float | None


class EventOut(BaseModel):
    tick: int
    round: int | None
    event_type: str
    actor_steamid: str | None
    actor_name: str | None
    actor_x: float | None
    actor_y: float | None
    actor_z: float | None
    victim_steamid: str | None
    victim_name: str | None
    victim_x: float | None
    victim_y: float | None
    victim_z: float | None
    weapon: str | None
    headshot: bool | None
    through_smoke: bool | None
    attacker_blind: bool | None
    assisted_flash: bool | None
    bomb_site_id: int | None


class TickPlayerOut(BaseModel):
    tick: int
    steamid: str
    x: float | None
    y: float | None
    z: float | None
    yaw: float | None
    side: str | None
    is_alive: bool | None
    health: int | None


class RoundDetailOut(BaseModel):
    match_id: uuid.UUID
    round: int
    players: list[PlayerOut]
    grenades: list[GrenadeOut]
    events: list[EventOut]
    ticks: list[TickPlayerOut]
