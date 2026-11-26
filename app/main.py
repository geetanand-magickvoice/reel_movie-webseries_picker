"""Reel — movie & series picker CRM with a MagickVoice "Let Riya decide" call.

Run:  uvicorn app.main:app --reload
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import BASE_DIR, get_settings
from .db import init_db
from .routers import auth, calls, profile, titles

PAGES = BASE_DIR / "app" / "static" / "pages"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


settings = get_settings()
app = FastAPI(title=f"{settings.app_name} CRM", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=settings.session_secret, max_age=60 * 60 * 24 * 14,
                   same_site="lax", https_only=settings.is_public_https)
app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")
for r in (auth.router, titles.router, profile.router, calls.router):
    app.include_router(r)


@app.get("/healthz", include_in_schema=False)
def healthz():
    return {"ok": True}


def _page(name: str, request: Request, need_login: bool = True):
    signed_in = bool(request.session.get("uid"))
    if need_login and not signed_in:
        return RedirectResponse("/login", status_code=303)
    if not need_login and signed_in:
        return RedirectResponse("/", status_code=303)
    return FileResponse(PAGES / name)


@app.get("/", include_in_schema=False)
def browse_page(request: Request):
    return _page("browse.html", request)


@app.get("/suggestions", include_in_schema=False)
def suggestions_page(request: Request):
    return _page("suggestions.html", request)


@app.get("/profile", include_in_schema=False)
def profile_page(request: Request):
    return _page("profile.html", request)


@app.get("/login", include_in_schema=False)
def login_page(request: Request):
    return _page("login.html", request, need_login=False)


@app.get("/signup", include_in_schema=False)
def signup_page(request: Request):
    return _page("signup.html", request, need_login=False)
