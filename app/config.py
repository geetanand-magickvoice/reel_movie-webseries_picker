"""Settings read from .env (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name, "").strip().lower()
    return default if not v else v in {"1", "true", "yes", "on"}


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Reel")
    public_base_url: str = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
    session_secret: str = os.getenv("SESSION_SECRET", "dev-session-secret-change-me")
    default_country_code: str = os.getenv("DEFAULT_COUNTRY_CODE", "+91")
    database_url: str = os.getenv("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'data' / 'reel.db'}"
    call_cooldown_seconds: int = int(os.getenv("CALL_COOLDOWN_SECONDS", "120") or 120)

    mv_api_base: str = os.getenv("MAGICKVOICE_API_BASE_URL", "https://staging.appi.magickvoice.com").rstrip("/")
    mv_app_url: str = os.getenv("MAGICKVOICE_APP_URL", "https://staging.app.magickvoice.com").rstrip("/")
    mv_api_key: str = os.getenv("MAGICKVOICE_API_KEY", "")
    mv_tenant_id: str = os.getenv("MAGICKVOICE_TENANT_ID", "")
    mv_account_id: str = os.getenv("MAGICKVOICE_ACCOUNT_ID", "")
    mv_prompt_id: str = os.getenv("MAGICKVOICE_PROMPT_ID", "")
    mv_caller_id: str = os.getenv("MAGICKVOICE_CALLER_ID", "")
    mv_pipeline: str = os.getenv("MAGICKVOICE_AI_PIPELINE", "platinum").strip().lower() or "platinum"
    mv_platinum_voice: str = os.getenv("MAGICKVOICE_PLATINUM_VOICE", "")
    mv_platinum_language: str = os.getenv("MAGICKVOICE_PLATINUM_LANGUAGE", "")
    mv_custom_stack: str = os.getenv("MAGICKVOICE_CUSTOM_VOICE_STACK_ID", "")
    mv_custom_voice: str = os.getenv("MAGICKVOICE_CUSTOM_VOICE", "")
    mv_custom_language: str = os.getenv("MAGICKVOICE_CUSTOM_LANGUAGE", "")
    mv_enable_recording: bool = _bool("MAGICKVOICE_ENABLE_RECORDING", True)
    mv_machine_detection: bool = _bool("MAGICKVOICE_MACHINE_DETECTION", False)
    mv_whatsapp_automation_id: str = os.getenv("MAGICKVOICE_WHATSAPP_AUTOMATION_ID", "").strip()
    mv_extra_automation_ids: tuple = tuple(_list("MAGICKVOICE_AUTOMATION_IDS"))
    webhook_token: str = os.getenv("WEBHOOK_TOKEN", "")
    mv_webhook_secret: str = os.getenv("MAGICKVOICE_WEBHOOK_SECRET", "")

    @property
    def mv_missing(self) -> list[str]:
        need = {"MAGICKVOICE_API_KEY": self.mv_api_key, "MAGICKVOICE_TENANT_ID": self.mv_tenant_id,
                "MAGICKVOICE_ACCOUNT_ID": self.mv_account_id, "MAGICKVOICE_PROMPT_ID": self.mv_prompt_id,
                "MAGICKVOICE_CALLER_ID": self.mv_caller_id}
        return [k for k, v in need.items() if not v]

    @property
    def automation_ids(self) -> list[str]:
        ids = [self.mv_whatsapp_automation_id] if self.mv_whatsapp_automation_id else []
        return ids + [i for i in self.mv_extra_automation_ids if i not in ids]

    @property
    def is_public_https(self) -> bool:
        u = self.public_base_url
        return u.startswith("https://") and "localhost" not in u and "127.0.0.1" not in u

    @property
    def webhook_url(self) -> str:
        url = f"{self.public_base_url}/api/webhooks/magickvoice"
        return f"{url}?token={self.webhook_token}" if self.webhook_token else url


@lru_cache
def get_settings() -> Settings:
    return Settings()
