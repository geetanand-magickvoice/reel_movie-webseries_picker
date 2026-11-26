"""Request bodies and JSON shapes for the API."""
from __future__ import annotations

from pydantic import BaseModel, Field

from .db import Call, Suggestion, Title, User
from .services.calls import OUTCOME_LABELS, STAGE_LABELS

AGE_GROUPS = ["under_13", "13_17", "18_28", "29_plus"]
LANGUAGES = ["english", "hindi", "telugu", "korean", "japanese"]
GENRES = ["animation", "comedy", "drama", "romance", "action", "thriller", "mystery", "fantasy", "sci-fi",
          "horror", "family", "adventure", "crime", "music"]


class SignupIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=160)
    phone: str = Field(min_length=6, max_length=20)
    password: str = Field(min_length=6, max_length=200)


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=6, max_length=20)
    age_group: str | None = None
    languages: list[str] = []
    genres: list[str] = []
    loved_titles: str | None = Field(default=None, max_length=500)
    disliked_titles: str | None = Field(default=None, max_length=500)
    whatsapp_opt_in: bool = True


def title_out(t: Title, saved: set[int] | None = None) -> dict:
    return {
        "id": t.id, "slug": t.slug, "name": t.name, "kind": t.kind, "runtime_minutes": t.runtime_minutes,
        "runtime_label": t.runtime_label, "genres": t.genres, "imdb": t.imdb, "fans": t.fans,
        "age_rating": t.age_rating, "moods": t.moods, "pace": t.pace, "language": t.language, "vibe": t.vibe,
        "section": t.section, "section_label": t.section_label, "saved": bool(saved and t.id in saved),
    }


def user_out(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "phone": u.phone, "age_group": u.age_group,
            "languages": u.languages or [], "genres": u.genres or [], "loved_titles": u.loved_titles,
            "disliked_titles": u.disliked_titles, "whatsapp_opt_in": u.whatsapp_opt_in,
            "member_since": u.created_at.isoformat() if u.created_at else None}


def suggestion_out(s: Suggestion) -> dict:
    return {"id": s.id, "rank": s.rank, "chosen": s.chosen, "watched": s.watched, "title_name": s.title_name,
            "title": title_out(s.title) if s.title else None}


def call_out(c: Call) -> dict:
    a = c.analysis or {}
    return {
        "id": c.id, "stage": c.stage, "stage_label": STAGE_LABELS.get(c.stage, c.stage), "status": c.status,
        "outcome": c.outcome, "outcome_label": OUTCOME_LABELS.get(c.outcome or "", c.outcome),
        "whatsapp_status": c.whatsapp_status, "summary": c.summary, "error": c.error,
        "mood": a.get("mood"), "watch_group": a.get("watch_group"), "phone": c.phone,
        "duration_seconds": c.duration_seconds, "recording_url": c.recording_url,
        "created_at": c.created_at.isoformat() + "Z", "suggestions": [suggestion_out(s) for s in c.suggestions],
    }
