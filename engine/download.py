"""Download source via one-time app proxy."""
from __future__ import annotations

import requests

from .log import log


def download(url: str, dest: str) -> None:
    log("download", "fetching source via proxy")
    with requests.get(url, stream=True, timeout=300, headers={"user-agent": "potongin-engine/1.0"}) as r:
        r.raise_for_status()
        size = 0
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                if chunk:
                    f.write(chunk)
                    size += len(chunk)
    log("download", f"done ({size} bytes)")