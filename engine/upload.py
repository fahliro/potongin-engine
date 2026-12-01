"""Upload a rendered clip back to the app (proxy to Drive)."""
from __future__ import annotations

import requests

from .log import log


def upload(cfg, idx: int, path: str) -> dict:
    log("upload", f"clip {idx + 1}")
    ua = "Mozilla/5.0 (compatible; potongin-engine/1.0)"
    with open(path, "rb") as f:
        resp = requests.post(
            cfg.upload_url,
            headers={
                "authorization": f"Bearer {cfg.callback_secret}",
                "user-agent": ua,
                "accept": "application/json",
            },
            data={"idx": str(idx)},
            files={"file": (path.split("/")[-1], f, "video/mp4")},
            timeout=600,
        )
    if not resp.ok:
        log("upload", f"FAILED status={resp.status_code} body={resp.text[:500]}")
    resp.raise_for_status()
    return resp.json()