from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy.orm import Session

from .. import magickvoice as mv
from ..config import get_settings
from ..db import Call, Suggestion, User, get_db
from ..schemas import call_out
from ..security import current_user
from ..services import calls as svc

router = APIRouter(prefix="/api", tags=["calls"])


def _own_call(db: Session, user: User, call_id: int) -> Call:
    call = db.get(Call, call_id)
    if not call or call.user_id != user.id:
        raise HTTPException(404, "Call not found")
    return call


@router.get("/calls/status")
def call_feature_status():
    """Lets the UI show whether the 'Let Riya decide' button can place real calls."""
    s = get_settings()
    return {"ready": not s.mv_missing, "missing": s.mv_missing, "whatsapp": bool(s.mv_whatsapp_automation_id),
            "caller_id": s.mv_caller_id}


@router.post("/calls")
def start_call(user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        call = svc.start_call(db, user)
    except svc.CallError as e:
        raise HTTPException(409, str(e)) from e
    if call.stage == "failed":
        raise HTTPException(502, call.error or "Could not start the call")
    return call_out(call)


@router.get("/calls")
def my_calls(user: User = Depends(current_user)):
    return [call_out(c) for c in user.calls]


@router.get("/calls/{call_id}")
def get_call(call_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    call = svc.maybe_sync(db, _own_call(db, user, call_id))
    return call_out(call)


@router.post("/calls/{call_id}/sync")
def sync_call(call_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        call = svc.maybe_sync(db, _own_call(db, user, call_id), force=True)
    except mv.MagickVoiceError as e:
        raise HTTPException(502, str(e)) from e
    return call_out(call)


@router.get("/suggestions")
def suggestions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    for c in user.calls:
        if c.stage in svc.ACTIVE_STAGES:
            svc.maybe_sync(db, c)
    return [call_out(c) for c in user.calls if c.stage != "failed" or c.suggestions]


@router.post("/suggestions/{suggestion_id}/watched")
def mark_watched(suggestion_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(Suggestion, suggestion_id)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Suggestion not found")
    s.watched = not s.watched
    db.commit()
    return {"ok": True, "watched": s.watched}


# ── MagickVoice → CRM ────────────────────────────────────────────

@router.post("/webhooks/magickvoice", include_in_schema=True)
async def magickvoice_webhook(
    request: Request, db: Session = Depends(get_db), token: str | None = Query(default=None),
    x_magick_signature: str | None = Header(default=None), x_magick_timestamp: str | None = Header(default=None),
    x_magick_event: str | None = Header(default=None), idempotency_key: str | None = Header(default=None),
):
    raw = (await request.body()).decode("utf-8", "replace")
    if not mv.authorize_webhook(token, raw, x_magick_signature, x_magick_timestamp):
        raise HTTPException(401, "Bad webhook token or signature")
    try:
        body = await request.json()
    except ValueError as e:
        raise HTTPException(400, "Body must be JSON") from e
    return svc.process_webhook(db, body, x_magick_event, idempotency_key)
