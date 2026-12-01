"""Upload a rendered clip back to the app (proxy to Drive)."""
from __future__ import annotations

import requests

from .log import log


def upload(cfg, idx: int, path: str) -> dict:
    log("upload", f"clip {idx + 1}")
    with open(path, "rb") as f:
        resp = requests.post(
            cfg.upload_url,
            headers={"authorization": f"Bearer {cfg.callback_secret}"},
            data={"idx": str(idx)},
            files={"file": (path.split("/")[-1], f, "video/mp4")},
            timeout=600,
        )
    resp.raise_for_status()
    return resp.json()