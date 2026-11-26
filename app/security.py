"""Password hashing (PBKDF2, stdlib only) and the logged-in-user dependency."""
from __future__ import annotations

import hashlib
import hmac
import os
import re

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .config import get_settings
from .db import User, get_db

_ITER = 200_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITER)
    return f"pbkdf2${_ITER}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, digest = stored.split("$")
    except ValueError:
        return False
    test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
    return hmac.compare_digest(test.hex(), digest)


def normalize_phone(raw: str | None) -> str | None:
    """Returns +<country><number> or None. 10-digit numbers get DEFAULT_COUNTRY_CODE."""
    if not raw:
        return None
    s = re.sub(r"[^\d+]", "", str(raw))
    if s.startswith("00"):
        s = "+" + s[2:]
    if not s.startswith("+"):
        digits = s.lstrip("0")
        if len(digits) == 10:
            s = get_settings().default_country_code + digits
        elif 11 <= len(digits) <= 15:
            s = "+" + digits
        else:
            return None
    return s if 9 <= len(s) - 1 <= 15 else None


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    uid = request.session.get("uid")
    user = db.get(User, uid) if uid else None
    if not user:
        raise HTTPException(401, "Please sign in")
    return user
