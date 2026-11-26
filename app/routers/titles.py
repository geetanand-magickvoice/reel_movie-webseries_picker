from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import Title, User, WatchlistItem, get_db
from ..schemas import title_out
from ..security import current_user

router = APIRouter(prefix="/api", tags=["titles"])


@router.get("/titles")
def list_titles(q: str = "", kind: str = "", section: str = "", mood: str = "", user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    titles = list(db.scalars(select(Title).order_by(Title.id)))
    q = q.strip().lower()
    if q:
        titles = [t for t in titles if q in t.name.lower() or any(q in g for g in t.genres) or q in (t.language or "").lower()]
    if kind in {"movie", "series"}:
        titles = [t for t in titles if t.kind == kind]
    if section:
        titles = [t for t in titles if t.section == section]
    if mood:
        titles = [t for t in titles if mood in t.moods]
    saved = {w.title_id for w in user.watchlist}
    return [title_out(t, saved) for t in titles]


@router.get("/titles/{slug}")
def get_title(slug: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = db.scalar(select(Title).where(Title.slug == slug))
    if not t:
        raise HTTPException(404, "Title not found")
    return title_out(t, {w.title_id for w in user.watchlist})


@router.get("/watchlist")
def watchlist(user: User = Depends(current_user)):
    return [title_out(w.title, {w.title_id}) for w in sorted(user.watchlist, key=lambda w: w.created_at, reverse=True)]


@router.post("/watchlist/{title_id}")
def toggle_watchlist(title_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(Title, title_id):
        raise HTTPException(404, "Title not found")
    item = next((w for w in user.watchlist if w.title_id == title_id), None)
    if item:
        user.watchlist.remove(item)
    else:
        user.watchlist.append(WatchlistItem(title_id=title_id))
    db.commit()
    return {"ok": True, "saved": item is None}
