import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["WEBHOOK_TOKEN"] = "tok"
os.environ["MAGICKVOICE_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app import magickvoice as mv  # noqa: E402
from app.main import app  # noqa: E402


def _client():
    c = TestClient(app)
    c.__enter__()
    return c


def _signup(c, email="a@b.com"):
    r = c.post("/api/auth/signup", json={"name": "Asha Rao", "email": email, "phone": "9876543210", "password": "secret1"})
    assert r.status_code == 200, r.text
    return r.json()["user"]


def test_signup_titles_profile():
    c = _client()
    u = _signup(c)
    assert u["phone"] == "+919876543210"
    titles = c.get("/api/titles").json()
    assert len(titles) == 86
    assert c.get("/api/titles", params={"mood": "scared"}).json()
    r = c.put("/api/profile", json={"name": "Asha", "phone": "+91 98765 43210", "languages": ["telugu", "bogus"],
                                    "genres": ["comedy"], "whatsapp_opt_in": False})
    assert r.json()["user"]["languages"] == ["telugu"]
    assert c.post(f"/api/watchlist/{titles[0]['id']}").json()["saved"] is True
    assert len(c.get("/api/watchlist").json()) == 1


def test_pages_need_login():
    c = TestClient(app)
    r = c.get("/suggestions", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_call_and_webhook(monkeypatch):
    c = _client()
    _signup(c, "call@b.com")
    sent = {}
    monkeypatch.setattr(mv, "create_call", lambda payload: sent.update(payload) or {"call_id": "mv-123", "status": "queued"})
    monkeypatch.setattr("app.config.Settings.mv_missing", property(lambda self: []))
    call = c.post("/api/calls").json()
    assert call["stage"] == "ringing"
    assert sent["recipient"]["phone"] == "+919876543210" and sent["config"]["prompt_variables"]["caller_name"] == "Asha"
    assert c.post("/api/calls").status_code == 409  # one call at a time

    body = {"event": "analysis.ready", "context": {
        "call": {"id": "mv-123", "status": "completed"},
        "analysis": {"dimensions": {"Call Outcome": "second_pick_chosen", "Suggested Titles": "Doraemon 2 | paddington two | Made Up Film",
                                    "Chosen Title": "Paddington 2", "Mood": "cozy"}}}}
    assert c.post("/api/webhooks/magickvoice", json=body).status_code == 401
    r = c.post("/api/webhooks/magickvoice?token=tok", json=body).json()
    assert r["stage"] == "done"
    sugg = c.get("/api/suggestions").json()[0]["suggestions"]
    assert [s["title_name"] for s in sugg][:2] == ["Stand By Me Doraemon 2", "Paddington 2"]
    assert [s["chosen"] for s in sugg] == [False, True, False]


def test_parse_flat_payload():
    p = mv.parse_payload({"call_id": "x", "status": "no-answer"})
    assert p["mv_call_id"] == "x" and p["status_class"] == "failed"
