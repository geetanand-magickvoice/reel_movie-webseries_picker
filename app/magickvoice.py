"""MagickVoice API client, outbound call payload, webhook auth and payload parsing.

Auth headers (MagickVoice → API keys): X-Platform-Key, X-Tenant-Id, X-Account-Id.
Endpoints used:
  POST /proxy/calls        start one outbound AI call
  GET  /proxy/calls/:id    call detail incl. status + call_analysis
  GET  /credits            connection test
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
from typing import Any

import httpx

from .config import get_settings


class MagickVoiceError(Exception):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


def _request(method: str, path: str, body: dict | None = None) -> dict:
    s = get_settings()
    if s.mv_missing:
        raise MagickVoiceError(f"MagickVoice is not configured. Missing: {', '.join(s.mv_missing)}")
    headers = {"Accept": "application/json", "X-Platform-Key": s.mv_api_key,
               "X-Tenant-Id": s.mv_tenant_id, "X-Account-Id": s.mv_account_id}
    try:
        r = httpx.request(method, f"{s.mv_api_base}{path}", headers=headers, json=body, timeout=20)
    except httpx.HTTPError as e:
        raise MagickVoiceError(f"Could not reach MagickVoice: {e}") from e
    try:
        data = r.json() if r.content else {}
    except ValueError:
        data = {"raw": r.text[:2000]}
    if r.status_code >= 400:
        msg = None
        if isinstance(data, dict):
            err = data.get("error")
            msg = data.get("message") or (err.get("message") if isinstance(err, dict) else err) or data.get("detail")
        raise MagickVoiceError(f"{msg or 'MagickVoice API error'} (HTTP {r.status_code})", r.status_code)
    return data


def create_call(payload: dict) -> dict:
    return _request("POST", "/proxy/calls", payload)


def fetch_call(mv_call_id: str) -> dict:
    return _request("GET", f"/proxy/calls/{mv_call_id}")


def fetch_credits() -> dict:
    return _request("GET", "/credits")


# ── outbound call payload ────────────────────────────────────────

def voice_settings() -> dict:
    s = get_settings()
    if s.mv_pipeline == "custom":
        return {"pipeline": "custom", "voice_stack_id": s.mv_custom_stack, "voice": s.mv_custom_voice,
                "language": s.mv_custom_language}
    return {"pipeline": s.mv_pipeline, "voice": s.mv_platinum_voice, "language": s.mv_platinum_language}


def build_call_payload(*, user, phone: str, external_ref_id: str, variables: dict) -> dict:
    """Same shape as the MagickVoice "Initiate Call" screen sends."""
    s = get_settings()
    v = voice_settings()
    if v["pipeline"] == "custom" and not v["voice_stack_id"]:
        raise MagickVoiceError("MAGICKVOICE_CUSTOM_VOICE_STACK_ID is required when MAGICKVOICE_AI_PIPELINE=custom")
    recipient = {
        "phone": phone,
        "name": user.name,
        # Available inside automations (e.g. the WhatsApp step) as {{callee.metadata.*}}
        "metadata": {**variables, "user_id": str(user.id), "email": user.email,
                     "external_ref_id": external_ref_id,
                     "suggestions_url": f"{s.public_base_url}/suggestions"},
    }
    if v.get("language"):
        recipient["language"] = v["language"]
    config = {
        "ai_pipeline": v["pipeline"],
        **({"voice_stack_id": v["voice_stack_id"]} if v["pipeline"] == "custom" else {}),
        **({"voice": v["voice"]} if v.get("voice") else {}),
        "prompt_template_id": s.mv_prompt_id,
        "caller_id": s.mv_caller_id,
        "prompt_variables": variables,
        "enable_recording": s.mv_enable_recording,
        "machine_detection": s.mv_machine_detection,
        "hangup_on_machine": s.mv_machine_detection,
    }
    payload: dict[str, Any] = {"external_ref_id": external_ref_id, "recipient": recipient, "config": config}
    if s.is_public_https:
        payload["webhook_url"] = s.webhook_url  # live status updates
    if s.automation_ids:
        payload["automation_ids"] = s.automation_ids
    return payload


def extract_call_id(resp: Any) -> str | None:
    if not isinstance(resp, dict):
        return None
    for layer in (resp, resp.get("data") or {}, resp.get("call") or {}, resp.get("interaction") or {}):
        if isinstance(layer, dict):
            for k in ("call_id", "core_resource_id", "id"):
                if layer.get(k):
                    return str(layer[k])
    return None


def redact(payload: dict) -> dict:
    out = dict(payload)
    if out.get("webhook_url"):
        out["webhook_url"] = re.sub(r"token=[^&]+", "token=***", out["webhook_url"])
    return out


# ── webhook auth ─────────────────────────────────────────────────

def verify_signature(raw_body: str, signature: str | None, timestamp: str | None, secret: str) -> bool:
    """X-Magick-Signature (HMAC-SHA256). Accepts the common signing-string / encoding variants."""
    if not secret or not signature:
        return False
    provided = [re.sub(r"^(sha256|v1|s)=", "", p.strip(), flags=re.I) for p in signature.split(",")]
    provided = [p for p in provided if p and not p.startswith("t=")]
    messages = [f"{timestamp}.{raw_body}", f"{timestamp}{raw_body}", raw_body] if timestamp else [raw_body]
    expected = []
    for m in messages:
        d = hmac.new(secret.encode(), m.encode(), hashlib.sha256).digest()
        expected += [d.hex(), base64.b64encode(d).decode(), base64.urlsafe_b64encode(d).decode().rstrip("=")]
    return any(hmac.compare_digest(p, e) or hmac.compare_digest(p.lower(), e) for p in provided for e in expected)


def authorize_webhook(token: str | None, raw_body: str, signature: str | None, timestamp: str | None) -> bool:
    s = get_settings()
    if not s.webhook_token and not s.mv_webhook_secret:
        return True  # dev mode: nothing configured
    if s.webhook_token and token and hmac.compare_digest(token, s.webhook_token):
        return True
    return bool(s.mv_webhook_secret and verify_signature(raw_body, signature, timestamp, s.mv_webhook_secret))


# ── payload parsing ──────────────────────────────────────────────

def norm_key(k: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(k).strip().lower()).strip("_")


def _text(v) -> str | None:
    if v is None or v == "":
        return None
    if isinstance(v, dict):
        inner = v.get("text", v.get("value", v.get("label")))
        return _text(inner) if not isinstance(inner, dict) else None
    if isinstance(v, list):
        return " | ".join(str(x) for x in v)
    s = str(v).strip()
    return None if s.lower() in {"", "null", "none", "n/a", "na", "not available", "unknown", "-"} else s


def _dimensions(analysis: dict) -> dict:
    raw = next((analysis[k] for k in ("dimensions", "custom_dimensions", "custom", "customDimensions")
                if isinstance(analysis.get(k), (dict, list))), None)
    dims: dict[str, Any] = {}
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and (k := item.get("key") or item.get("name") or item.get("label")):
                dims[norm_key(k)] = item.get("value", item.get("result"))
    elif isinstance(raw, dict):
        for k, v in raw.items():
            dims[norm_key(k)] = v["value"] if isinstance(v, dict) and "value" in v else v
    return dims


def split_titles(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"\s*(?:\||;|\n)\s*", raw)
    return [p.strip(" .\"'") for p in parts if p and p.strip(" .\"'") and p.strip().lower() not in {"n/a", "none"}]


def normalize_analysis(analysis) -> dict | None:
    if not isinstance(analysis, dict):
        return None
    common = analysis.get("common") if isinstance(analysis.get("common"), dict) else {}
    d = _dimensions(analysis)
    g = lambda *keys: next((t for k in keys if (t := _text(d.get(k)))), None)  # noqa: E731
    result = {
        "outcome": g("call_outcome", "outcome"),
        "suggested_titles": split_titles(g("suggested_titles", "suggestions", "titles_pitched")),
        "chosen_title": g("chosen_title", "selected_title"),
        "mood": g("mood"),
        "watch_group": g("watch_group"),
        "format_preference": g("format_preference"),
        "content_language": g("content_language"),
        "call_language": g("call_language"),
        "sentiment": g("call_sentiment", "sentiment"),
        "summary": g("call_summary") or _text(common.get("summary") or analysis.get("summary")),
        "dimensions": d,
    }
    return result if (d or result["summary"]) else None


_QUEUED = {"queued", "initiating", "initiated", "pending", "created", "ringing", "dialing", "scheduled"}
_ACTIVE = {"in progress", "executing", "active", "answered", "started", "connected", "ongoing"}
_DONE = {"completed", "complete", "ended", "finished", "success", "succeeded"}
_FAILED = {"failed", "no answer", "busy", "cancelled", "canceled", "rejected", "error", "abandoned", "missed",
           "not answered", "voicemail"}


def classify_status(status: str | None) -> str | None:
    if not status:
        return None
    s = re.sub(r"[_-]+", " ", str(status).strip().lower())
    for name, group in (("completed", _DONE), ("failed", _FAILED), ("active", _ACTIVE), ("queued", _QUEUED)):
        if s in group:
            return name
    return "unknown"


def parse_payload(body: dict, event_header: str | None = None) -> dict:
    """Automation envelope {event, context:{call, callee, analysis}} or flat {call_id, status, call_analysis}."""
    root = body if isinstance(body, dict) else {}
    ctx = next((x for x in (root.get("context"), root.get("data")) if isinstance(x, dict)), root)
    call = next((x for x in (ctx.get("call"), root.get("call")) if isinstance(x, dict)), {})
    callee = next((x for x in (ctx.get("callee"), root.get("callee"), ctx.get("recipient"), root.get("recipient"),
                               call.get("recipient")) if isinstance(x, dict)), {})
    meta = callee.get("metadata") if isinstance(callee.get("metadata"), dict) else {}

    def get(*keys):
        for layer in (call, ctx, root):
            for k in keys:
                if layer.get(k) not in (None, ""):
                    return layer[k]
        return None

    analysis_obj = next((x for x in (ctx.get("analysis"), root.get("analysis"), call.get("call_analysis"),
                                     ctx.get("call_analysis"), root.get("call_analysis"), call.get("analysis"))
                         if isinstance(x, dict)), None)
    status = get("status", "call_status", "state")
    event = event_header or root.get("event") or root.get("type") or root.get("event_type")

    def num(v):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return None

    mv_id = get("call_id", "core_resource_id", "id")
    return {
        "event": event,
        "mv_call_id": str(mv_id) if mv_id else None,
        "external_ref_id": get("external_ref_id") or meta.get("external_ref_id"),
        "user_id": meta.get("user_id"),
        "phone": callee.get("phone") or get("to_number", "phone"),
        "status": str(status) if status else None,
        "status_class": classify_status(status) or ("completed" if event and "analysis" in str(event).lower() else None),
        "analysis": normalize_analysis(analysis_obj),
        "recording_url": get("recording_url", "recordingUrl"),
        "duration_seconds": num(get("duration_seconds", "duration", "talk_time_seconds")),
        "via_automation": isinstance(root.get("context"), dict),
        "whatsapp_status": _text(root.get("whatsapp_status") or ctx.get("whatsapp_status")),
    }
