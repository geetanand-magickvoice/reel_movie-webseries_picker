from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import User, get_db
from ..schemas import LoginIn, SignupIn, user_out
from ..security import current_user, hash_password, normalize_phone, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup")
def signup(body: SignupIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(422, "Enter a valid email")
    phone = normalize_phone(body.phone)
    if not phone:
        raise HTTPException(422, "Enter a valid phone number, e.g. 98xxxxxxxx or +9198xxxxxxxx")
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    user = User(name=body.name.strip(), email=email, phone=phone, password_hash=hash_password(body.password),
                languages=["english"], genres=[])
    db.add(user)
    db.commit()
    request.session["uid"] = user.id
    return {"ok": True, "user": user_out(user)}


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    request.session["uid"] = user.id
    return {"ok": True, "user": user_out(user)}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)
