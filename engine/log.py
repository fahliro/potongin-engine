"""Logging with secret redaction."""
from __future__ import annotations

import os
import re
import sys

_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{6,}"),
    re.compile(r"gsk_[A-Za-z0-9_-]{6,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]+"),
    re.compile(r"https?://\S*(token|secret|key)\S*", re.IGNORECASE),
]


def redact(msg: str) -> str:
    for pat in _PATTERNS:
        msg = pat.sub("***", msg)
    return msg


def log(step: str, msg: str) -> None:
    print(f"[{step}] {redact(msg)}", file=sys.stderr, flush=True)


def mask_env(names: list[str]) -> None:
    for name in names:
        val = os.environ.get(name)
        if val:
            print(f"::add-mask::{val}", file=sys.stderr, flush=True)