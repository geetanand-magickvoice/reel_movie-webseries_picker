"""SQLAlchemy models + session. SQLite by default (DATABASE_URL to change)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from .config import BASE_DIR, get_settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(20), index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    age_group: Mapped[str | None] = mapped_column(String(20), nullable=True)      # under_13 | 13_17 | 18_28 | 29_plus
    languages: Mapped[list] = mapped_column(JSON, default=list)                  # english / hindi / telugu ...
    genres: Mapped[list] = mapped_column(JSON, default=list)
    loved_titles: Mapped[str | None] = mapped_column(Text, nullable=True)
    disliked_titles: Mapped[str | None] = mapped_column(Text, nullable=True)
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    calls: Mapped[list["Call"]] = relationship(back_populates="user", order_by="Call.created_at.desc()")
    watchlist: Mapped[list["WatchlistItem"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Title(Base):
    __tablename__ = "titles"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    kind: Mapped[str] = mapped_column(String(10))                 # movie | series
    runtime_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    runtime_label: Mapped[str | None] = mapped_column(String(60), nullable=True)
    genres: Mapped[list] = mapped_column(JSON, default=list)
    imdb: Mapped[float | None] = mapped_column(Float, nullable=True)
    fans: Mapped[int | None] = mapped_column(Integer, nullable=True)
    age_rating: Mapped[str] = mapped_column(String(8))
    moods: Mapped[list] = mapped_column(JSON, default=list)
    pace: Mapped[str | None] = mapped_column(String(20), nullable=True)
    language: Mapped[str | None] = mapped_column(String(80), nullable=True)
    vibe: Mapped[str | None] = mapped_column(Text, nullable=True)
    section: Mapped[str] = mapped_column(String(30), index=True)
    section_label: Mapped[str] = mapped_column(String(60))


class WatchlistItem(Base):
    __tablename__ = "watchlist"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title_id: Mapped[int] = mapped_column(ForeignKey("titles.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    user: Mapped[User] = relationship(back_populates="watchlist")
    title: Mapped[Title] = relationship()


class Call(Base):
    """One "Let Riya decide" outbound call."""
    __tablename__ = "calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    external_ref_id: Mapped[str | None] = mapped_column(String(60), unique=True, index=True, nullable=True)
    mv_call_id: Mapped[str | None] = mapped_column(String(80), unique=True, index=True, nullable=True)
    phone: Mapped[str] = mapped_column(String(20))
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)       # raw MagickVoice status
    stage: Mapped[str] = mapped_column(String(30), default="requested")       # requested|ringing|on_call|analysing|done|failed
    outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)      # analysis call_outcome
    whatsapp_status: Mapped[str] = mapped_column(String(20), default="off")   # off|scheduled|sent|skipped|failed
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    recording_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="calls")
    suggestions: Mapped[list["Suggestion"]] = relationship(back_populates="call", order_by="Suggestion.rank",
                                                           cascade="all, delete-orphan")


class Suggestion(Base):
    """A title Riya pitched on a call."""
    __tablename__ = "suggestions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("calls.id"), index=True)
    title_id: Mapped[int | None] = mapped_column(ForeignKey("titles.id"), nullable=True)
    title_name: Mapped[str] = mapped_column(String(160))
    rank: Mapped[int] = mapped_column(Integer, default=1)
    chosen: Mapped[bool] = mapped_column(Boolean, default=False)
    watched: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    call: Mapped[Call] = relationship(back_populates="suggestions")
    title: Mapped[Title | None] = relationship()


class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    delivery_id: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    event: Mapped[str | None] = mapped_column(String(80), nullable=True)
    call_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result: Mapped[str | None] = mapped_column(String(200), nullable=True)
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


_settings = get_settings()
if _settings.database_url.startswith("sqlite:///"):
    Path(_settings.database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(_settings.database_url,
                       connect_args={"check_same_thread": False} if _settings.database_url.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables and load data/catalog.json into the titles table (upsert by slug)."""
    Base.metadata.create_all(engine)
    catalog = json.loads((BASE_DIR / "data" / "catalog.json").read_text(encoding="utf-8"))
    with SessionLocal() as db:
        existing = {t.slug: t for t in db.scalars(select(Title))}
        for item in catalog:
            t = existing.get(item["slug"]) or Title(slug=item["slug"])
            for k, v in item.items():
                setattr(t, k, v)
            db.add(t)
        db.commit()
