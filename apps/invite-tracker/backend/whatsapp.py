"""WhatsApp provider adapter: wa.me Click-to-Chat (default) + optional Meta Cloud API."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.parse import quote

import httpx


@dataclass(frozen=True)
class WhatsAppConfig:
    provider: str
    access_token: str
    phone_number_id: str
    api_version: str
    verify_token: str

    @property
    def cloud_api_ready(self) -> bool:
        return bool(self.access_token and self.phone_number_id)


def load_whatsapp_config() -> WhatsAppConfig:
    provider = os.getenv("WHATSAPP_PROVIDER", "wa_me").strip().lower()
    if provider not in ("wa_me", "cloud_api"):
        provider = "wa_me"
    return WhatsAppConfig(
        provider=provider,
        access_token=os.getenv("META_WA_ACCESS_TOKEN", "").strip(),
        phone_number_id=os.getenv("META_WA_PHONE_NUMBER_ID", "").strip(),
        api_version=os.getenv("META_WA_API_VERSION", "v21.0").strip() or "v21.0",
        verify_token=os.getenv("META_WA_VERIFY_TOKEN", "").strip(),
    )


def build_wa_me_url(digits: str, message: str) -> str:
    """Build official WhatsApp Click-to-Chat URL (works on mobile & desktop)."""
    clean_digits = "".join(ch for ch in digits if ch.isdigit())
    return f"https://wa.me/{clean_digits}?text={quote(message, safe='')}"


def build_wa_web_url(digits: str, message: str) -> str:
    """Build direct WhatsApp Web URL (skips wa.me redirect, preserving 4-byte UTF-8 emojis)."""
    clean_digits = "".join(ch for ch in digits if ch.isdigit())
    return f"https://web.whatsapp.com/send?phone={clean_digits}&text={quote(message, safe='')}"


def build_wa_api_url(digits: str, message: str) -> str:
    """Build direct api.whatsapp.com send URL."""
    clean_digits = "".join(ch for ch in digits if ch.isdigit())
    return f"https://api.whatsapp.com/send?phone={clean_digits}&text={quote(message, safe='')}"


async def send_via_cloud_api(
    digits: str,
    message: str,
    config: Optional[WhatsAppConfig] = None,
    template_name: str = "",
    media_url: str = "",
    language_code: str = "en",
) -> Dict[str, Any]:
    """Send a message using Meta's official WhatsApp Cloud API.

    Note: Outside the 24-hour customer service window, Meta requires an approved
    message template (`template_name`). Text messages work inside an active window.
    """
    cfg = config or load_whatsapp_config()
    if not cfg.cloud_api_ready:
        return {
            "ok": False,
            "status": "failed",
            "provider_message_id": "",
            "error_detail": (
                "Meta WhatsApp Cloud API is not configured. Set META_WA_ACCESS_TOKEN and "
                "META_WA_PHONE_NUMBER_ID in .env (or use the free wa.me Click-to-Chat mode)."
            ),
        }

    clean_digits = "".join(ch for ch in digits if ch.isdigit())
    url = f"https://graph.facebook.com/{cfg.api_version}/{cfg.phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {cfg.access_token}",
        "Content-Type": "application/json",
    }

    if template_name:
        components = []
        if media_url:
            components.append(
                {
                    "type": "header",
                    "parameters": [{"type": "image", "image": {"link": media_url}}],
                }
            )
        payload: Dict[str, Any] = {
            "messaging_product": "whatsapp",
            "to": clean_digits,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
            },
        }
        if components:
            payload["template"]["components"] = components
    else:
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_digits,
            "type": "text",
            "text": {"preview_url": True, "body": message},
        }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
        data = resp.json() if resp.content else {}
        if 200 <= resp.status_code < 300:
            messages = data.get("messages") or []
            msg_id = messages[0].get("id", "") if messages else ""
            return {
                "ok": True,
                "status": "sent",
                "provider_message_id": msg_id,
                "error_detail": "",
            }
        err = data.get("error", {}) if isinstance(data, dict) else {}
        return {
            "ok": False,
            "status": "failed",
            "provider_message_id": "",
            "error_detail": err.get("message") or f"HTTP {resp.status_code}: {resp.text[:240]}",
        }
    except httpx.HTTPError as exc:
        return {
            "ok": False,
            "status": "failed",
            "provider_message_id": "",
            "error_detail": str(exc),
        }
