"""Send events to the n8n workflow.

Best effort: if n8n is down or not configured, the leave request still works.
"""
import logging

import httpx

from app.config import get_n8n_base_url, get_n8n_webhook_secret

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 3.0


def send_event(webhook_path: str, payload: dict) -> bool:
    """POST the payload to the n8n webhook. Returns True if n8n accepted it."""
    base_url = get_n8n_base_url()
    if not base_url:
        return False

    url = f"{base_url.rstrip('/')}/webhook/{webhook_path}"
    headers = {"X-Webhook-Secret": get_n8n_webhook_secret()}
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("n8n event failed", extra={"webhook": webhook_path, "error": str(exc)})
        return False
    logger.info("n8n event sent", extra={"webhook": webhook_path})
    return True
