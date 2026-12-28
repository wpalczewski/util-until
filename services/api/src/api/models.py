"""SQLAlchemy models (database tables). API response shapes live in schemas.py."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String, func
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


class HeDamage(Base):
    """Metric G1 (docs/metrics.md): health one HE grenade took from enemies, teammates, the thrower.

    Written by services/analytics (one row per HE grenade of a match); here only the table.
    """

    __tablename__ = "he_damage"

    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), primary_key=True
    )
    grenade_id: Mapped[int] = mapped_column(primary_key=True)  # grenades.grenade_id of the match
    round: Mapped[int]
    thrower_steamid: Mapped[str] = mapped_column(String(20))  # uint64 as text, like in Parquet
    enemy_health: Mapped[int]  # sum of dmg_health dealt to the other side
    team_health: Mapped[int]  # ... to teammates (the thrower not included)
    self_health: Mapped[int]  # ... to the thrower
    enemies_hit: Mapped[int]  # distinct enemies that took damage
    # Another HE of the same thrower detonated in the same tick: damage cannot be split
    # between them, so the first one gets it all and both are flagged.
    ambiguous: Mapped[bool]


class FireDamage(Base):
    """Metric G2 (docs/metrics.md): health one molotov or incendiary fire took.

    Written by services/analytics (one row per molotov/incendiary of a match); here only the table.
    """

    __tablename__ = "fire_damage"

    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), primary_key=True
    )
    grenade_id: Mapped[int] = mapped_column(primary_key=True)  # grenades.grenade_id of the match
    round: Mapped[int]
    grenade_type: Mapped[str] = mapped_column(String(16))  # molotov | incendiary
    thrower_steamid: Mapped[str] = mapped_column(String(20))  # uint64 as text, like in Parquet
    enemy_health: Mapped[int]  # sum of dmg_health dealt to the other side
    team_health: Mapped[int]  # ... to teammates (the thrower not included)
    self_health: Mapped[int]  # ... to the thrower
    enemies_hit: Mapped[int]  # distinct enemies that took damage
    ignited: Mapped[bool]  # False: the grenade never started a fire, so all sums are 0
    # Another fire of the same thrower burned at the same time: a hit in the shared time
    # goes to the fire that started first and both are flagged.
    ambiguous: Mapped[bool]


class FlashEffects(Base):
    """Metric G3 (docs/metrics.md): whom one flashbang blinded, living players only.

    Written by services/analytics (one row per flash of a match); here only the table.
    """

    __tablename__ = "flash_effects"

    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), primary_key=True
    )
    grenade_id: Mapped[int] = mapped_column(primary_key=True)  # grenades.grenade_id of the match
    round: Mapped[int]
    thrower_steamid: Mapped[str] = mapped_column(String(20))  # uint64 as text, like in Parquet
    # The nullable columns are NULL (unknown, not zero) when the flash is ambiguous.
    enemies_blinded: Mapped[int | None]
    # Raw flash_duration values from the demo; their unit is not confirmed yet.
    enemy_duration_sum: Mapped[float | None]
    enemy_duration_max: Mapped[float | None]
    teammates_blinded: Mapped[int | None]  # the thrower not included
    self_blinded: Mapped[bool | None]
    assisted_kills: Mapped[int | None]  # kills with a flash assist credited to this flash
    # Another flash detonated in the same tick: nobody can tell which one blinded whom.
    ambiguous: Mapped[bool]


class UnusedGrenades(Base):
    """Metric G4 (docs/metrics.md): grenades a player still carried when they died.

    Written by services/analytics (one row per counted death of a match, also when all counts
    are 0); here only the table.
    """

    __tablename__ = "unused_grenades"

    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), primary_key=True
    )
    # Only the first death of a player in a round counts, so these two identify a row.
    round: Mapped[int] = mapped_column(primary_key=True)
    victim_steamid: Mapped[str] = mapped_column(String(20), primary_key=True)
    side: Mapped[str | None] = mapped_column(String(2))  # T | CT, the victim's side
    tick: Mapped[int]  # tick of the death
    smokes: Mapped[int]
    flashes: Mapped[int]
    hes: Mapped[int]
    molotovs: Mapped[int]
    incendiaries: Mapped[int]
