"""Signed callback to the app."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json

import requests

from .log import log


def _sign(secret: str, body: str) -> str:
    digest = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def send(cfg, payload: dict) -> None:
    body = json.dumps(payload, separators=(",", ":"))
    sig = _sign(cfg.callback_secret, f"{cfg.job_id}.{body}")
    resp = requests.post(
        cfg.callback_url,
        data=body,
        headers={
            "content-type": "application/json",
            "x-potongin-signature": sig,
            "authorization": f"Bearer {cfg.callback_secret}",
            "user-agent": "Mozilla/5.0 (compatible; potongin-engine/1.0)",
        },
        timeout=120,
    )
    log("callback", f"status={resp.status_code}")
    resp.raise_for_status()