"""Starts "Let Riya decide" calls and turns MagickVoice updates into calls + suggestions."""
from __future__ import annotations

import difflib
import re
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import magickvoice as mv
from ..config import get_settings
from ..db import Call, Suggestion, Title, User, WebhookEvent, utcnow

ACTIVE_STAGES = {"requested", "ringing", "on_call", "analysing"}
STAGE_LABELS = {
    "requested": "Calling you…", "ringing": "Ringing your phone", "on_call": "On call with Riya",
    "analysing": "Picking your titles", "done": "Done", "failed": "Call didn't connect",
}
OUTCOME_LABELS = {
    "first_pick_chosen": "Picked Riya's first suggestion", "second_pick_chosen": "Picked the second suggestion",
    "reroll_pick_chosen": "Picked after a reroll", "ideas_given_undecided": "Got ideas, still deciding",
    "dropped_before_pick": "Call ended before a pick", "not_interested": "Not interested",
    "wrong_number": "Wrong number", "out_of_scope": "Out of scope", "no_response": "No response",
    "abusive": "Ended early", "technical_issue": "Line problems",
}


class CallError(Exception):
    pass


# ── catalog matching ─────────────────────────────────────────────

def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower().replace("&", "and"))


def match_title(db: Session, name: str) -> Title | None:
    titles = list(db.scalars(select(Title)))
    by_key = {_key(t.name): t for t in titles}
    k = _key(name)
    if k in by_key:
        return by_key[k]
    for tk, t in by_key.items():  # "Doraemon 2" vs "Stand By Me Doraemon 2"
        if len(k) >= 5 and (k in tk or tk in k):
            return t
    close = difflib.get_close_matches(k, list(by_key), n=1, cutoff=0.8)
    return by_key[close[0]] if close else None


# ── start a call ─────────────────────────────────────────────────

def prompt_variables(user: User) -> dict:
    """Values for the Reel prompt template ({{caller_name}} etc.). Unused ones are ignored by MagickVoice."""
    na = "Not available"
    return {
        "caller_name": user.name.split()[0] if user.name else "there",
        "age_group": user.age_group or na,
        "preferred_languages": ", ".join(user.languages or []) or na,
        "favourite_genres": ", ".join(user.genres or []) or na,
        "loved_titles": user.loved_titles or na,
        "disliked_titles": user.disliked_titles or na,
    }


def start_call(db: Session, user: User) -> Call:
    s = get_settings()
    last = db.scalar(select(Call).where(Call.user_id == user.id).order_by(Call.created_at.desc()).limit(1))
    if last and last.stage in ACTIVE_STAGES and last.created_at > utcnow() - timedelta(minutes=15):
        raise CallError("Riya is already on a call with you. Check your phone!")
    if last and last.created_at > utcnow() - timedelta(seconds=s.call_cooldown_seconds):
        raise CallError("You just had a call. Give it a couple of minutes before asking again.")
    if not user.phone:
        raise CallError("Add your phone number in Profile first.")

    whatsapp = "scheduled" if (s.mv_whatsapp_automation_id and user.whatsapp_opt_in) else "off"
    call = Call(user=user, phone=user.phone, external_ref_id=f"reel-{uuid.uuid4().hex[:12]}", whatsapp_status=whatsapp)
    db.add(call)
    db.flush()
    try:
        payload = mv.build_call_payload(user=user, phone=user.phone, external_ref_id=call.external_ref_id,
                                        variables=prompt_variables(user))
        if not user.whatsapp_opt_in and s.mv_whatsapp_automation_id:
            payload["automation_ids"] = [i for i in payload.get("automation_ids", []) if i != s.mv_whatsapp_automation_id]
            if not payload["automation_ids"]:
                payload.pop("automation_ids")
        call.request_payload = mv.redact(payload)
        resp = mv.create_call(payload)
        call.mv_call_id = mv.extract_call_id(resp)
        call.status = (resp.get("status") if isinstance(resp, dict) else None) or "queued"
        call.stage = "ringing"
    except mv.MagickVoiceError as e:
        call.stage, call.error, call.whatsapp_status = "failed", str(e), "skipped" if whatsapp == "scheduled" else "off"
    db.commit()
    return call


# ── apply updates ────────────────────────────────────────────────

def _save_suggestions(db: Session, call: Call, a: dict) -> None:
    names = list(a.get("suggested_titles") or [])
    chosen = a.get("chosen_title")
    if chosen and not any(_key(chosen) == _key(n) for n in names):
        names.append(chosen)
    # "A, B" in one field: split on commas only when the whole string isn't a catalog title.
    if len(names) == 1 and "," in names[0] and not match_title(db, names[0]):
        names = [n.strip() for n in names[0].split(",") if n.strip()]
    call.suggestions.clear()
    db.flush()
    chosen_title = match_title(db, chosen) if chosen else None
    seen = set()
    for rank, name in enumerate(names, start=1):
        title = match_title(db, name)
        key = title.id if title else _key(name)
        if key in seen:
            continue
        seen.add(key)
        is_chosen = bool(chosen) and ((title is not None and title == chosen_title) or _key(name) == _key(chosen))
        call.suggestions.append(Suggestion(user_id=call.user_id, title=title, title_name=title.name if title else name,
                                           rank=rank, chosen=is_chosen))


def find_call(db: Session, parsed: dict) -> Call | None:
    if parsed.get("mv_call_id"):
        if c := db.scalar(select(Call).where(Call.mv_call_id == parsed["mv_call_id"])):
            return c
    if parsed.get("external_ref_id"):
        if c := db.scalar(select(Call).where(Call.external_ref_id == str(parsed["external_ref_id"]))):
            return c
    if str(parsed.get("user_id") or "").isdigit():  # newest open call of that user
        return db.scalar(select(Call).where(Call.user_id == int(parsed["user_id"]), Call.stage.in_(ACTIVE_STAGES))
                         .order_by(Call.created_at.desc()).limit(1))
    return None


def apply_update(db: Session, call: Call, parsed: dict) -> Call:
    if parsed.get("mv_call_id") and not call.mv_call_id:
        call.mv_call_id = parsed["mv_call_id"]
    if parsed.get("status"):
        call.status = parsed["status"]
    if parsed.get("recording_url"):
        call.recording_url = parsed["recording_url"]
    if parsed.get("duration_seconds") is not None:
        call.duration_seconds = parsed["duration_seconds"]

    a = parsed.get("analysis")
    if a and call.stage != "done":
        call.analysis = {k: v for k, v in a.items()}
        call.outcome = a.get("outcome")
        call.summary = a.get("summary") or call.summary
        _save_suggestions(db, call, a)
        call.stage = "done"
    elif not a and call.stage != "done":
        sc = parsed.get("status_class")
        if sc == "failed":
            call.stage = "failed"
            if call.whatsapp_status == "scheduled":
                call.whatsapp_status = "skipped"
        elif sc == "completed":
            call.stage = "analysing"
        elif sc == "active":
            call.stage = "on_call"
    # The automation's Webhook step runs after its WhatsApp step, so an analysis delivered
    # by the automation means the WhatsApp message went out (unless the body says otherwise).
    if a and parsed.get("via_automation") and call.whatsapp_status == "scheduled":
        call.whatsapp_status = "sent"
    if parsed.get("whatsapp_status"):
        call.whatsapp_status = parsed["whatsapp_status"].lower()
    db.flush()
    return call


def process_webhook(db: Session, body: dict, event_header: str | None, delivery_id: str | None) -> dict:
    if delivery_id and db.scalar(select(WebhookEvent.id).where(WebhookEvent.delivery_id == delivery_id)):
        return {"ok": True, "duplicate": True}
    parsed = mv.parse_payload(body, event_header)
    if not parsed["analysis"] and parsed["status_class"] == "completed" and parsed["mv_call_id"] \
            and not get_settings().mv_missing:
        try:
            detail = mv.parse_payload(mv.fetch_call(parsed["mv_call_id"]))
            for k in ("analysis", "recording_url", "duration_seconds"):
                parsed[k] = parsed[k] or detail[k]
        except mv.MagickVoiceError:
            pass
    call = find_call(db, parsed)
    result = {"ok": True, "call_id": call.id if call else None}
    if call:
        apply_update(db, call, parsed)
        result.update(stage=call.stage, suggestions=[s.title_name for s in call.suggestions])
    else:
        result.update(ok=False, error="No matching call in the CRM")
    db.add(WebhookEvent(delivery_id=delivery_id, event=parsed["event"], call_id=call.id if call else None,
                        result=(f"{call.stage} {call.outcome or ''}".strip() if call else "unmatched"), payload=body))
    db.commit()
    return result


def maybe_sync(db: Session, call: Call, force: bool = False) -> Call:
    """Pull status/analysis from MagickVoice for an open call (works without a public webhook URL)."""
    if not call.mv_call_id or call.stage in {"done", "failed"} or get_settings().mv_missing:
        return call
    if not force and call.last_synced_at and call.last_synced_at > utcnow() - timedelta(seconds=10):
        return call
    call.last_synced_at = utcnow()
    try:
        apply_update(db, call, mv.parse_payload(mv.fetch_call(call.mv_call_id)))
    except mv.MagickVoiceError as e:
        if force:
            raise
        call.error = str(e)
    db.commit()
    return call
