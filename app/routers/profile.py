from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import User, get_db
from ..schemas import AGE_GROUPS, GENRES, LANGUAGES, ProfileIn, user_out
from ..security import current_user, normalize_phone

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("")
def get_profile(user: User = Depends(current_user)):
    stats = {"calls": len(user.calls), "suggestions": sum(len(c.suggestions) for c in user.calls),
             "saved": len(user.watchlist)}
    return {"user": user_out(user), "stats": stats,
            "options": {"age_groups": AGE_GROUPS, "languages": LANGUAGES, "genres": GENRES}}


@router.put("")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    phone = normalize_phone(body.phone)
    if not phone:
        raise HTTPException(422, "Enter a valid phone number")
    if body.age_group and body.age_group not in AGE_GROUPS:
        raise HTTPException(422, "Unknown age group")
    user.name, user.phone = body.name.strip(), phone
    user.age_group = body.age_group or None
    user.languages = [x for x in body.languages if x in LANGUAGES]
    user.genres = [x for x in body.genres if x in GENRES]
    user.loved_titles = (body.loved_titles or "").strip() or None
    user.disliked_titles = (body.disliked_titles or "").strip() or None
    user.whatsapp_opt_in = body.whatsapp_opt_in
    db.commit()
    return {"ok": True, "user": user_out(user)}
