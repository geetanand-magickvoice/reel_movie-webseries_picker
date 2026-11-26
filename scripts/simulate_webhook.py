"""Fake the MagickVoice "After analysis is ready" automation webhook for a user's latest call.

  python scripts/simulate_webhook.py                         # latest call of the newest user
  python scripts/simulate_webhook.py --email you@example.com --titles "Coco | Paddington 2" --chosen Coco

Creates a demo call first when the user has none (so it works without MagickVoice credentials).
"""
from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import Call, SessionLocal, User, init_db  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--email")
p.add_argument("--base", default="http://localhost:8000")
p.add_argument("--titles", default="Stand By Me Doraemon 2 | Paddington 2")
p.add_argument("--chosen", default="Paddington 2")
p.add_argument("--mood", default="cozy")
p.add_argument("--outcome", default="second_pick_chosen")
args = p.parse_args()

init_db()
with SessionLocal() as db:
    q = select(User).where(User.email == args.email.lower()) if args.email else select(User).order_by(User.id.desc())
    user = db.scalar(q.limit(1))
    if not user:
        sys.exit("No user found. Sign up in the app first.")
    call = db.scalar(select(Call).where(Call.user_id == user.id).order_by(Call.created_at.desc()).limit(1))
    if not call or call.stage == "done":
        call = Call(user_id=user.id, phone=user.phone, external_ref_id=f"reel-demo-{uuid.uuid4().hex[:8]}",
                    stage="on_call", whatsapp_status="scheduled" if get_settings().mv_whatsapp_automation_id else "off")
        db.add(call)
        db.commit()
    ref, call_id = call.external_ref_id, call.mv_call_id or f"demo-{uuid.uuid4().hex[:10]}"

body = {
    "event": "call.analysis_ready",
    "context": {
        "call": {"id": call_id, "status": "completed", "duration_seconds": 131, "external_ref_id": ref},
        "callee": {"phone": user.phone, "name": user.name, "metadata": {"user_id": str(user.id), "external_ref_id": ref}},
        "analysis": {
            "common": {"summary": f"{user.name.split()[0]} wanted something {args.mood} for a family night; Riya pitched two picks."},
            "dimensions": {"Call Outcome": args.outcome, "Suggested Titles": args.titles, "Chosen Title": args.chosen,
                           "Mood": args.mood, "Watch Group": "family_with_kids", "Call Language": "english"},
        },
    },
}
s = get_settings()
r = httpx.post(f"{args.base}/api/webhooks/magickvoice", params={"token": s.webhook_token} if s.webhook_token else None,
               json=body, headers={"Idempotency-Key": uuid.uuid4().hex})
print(r.status_code, r.json())
