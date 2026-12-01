"""Engine configuration & BYOK pull."""
from __future__ import annotations

import os
from dataclasses import dataclass

import requests

CONTRACT_VERSION = "2026-12-01.1"


@dataclass
class Config:
    job_id: str
    idempotency_key: str
    source_url: str
    source_name: str
    source_bytes: int
    callback_url: str
    callback_secret: str
    upload_url: str
    subtitles_enabled: bool
    base_url: str
    api_key: str
    chat_model: str
    whisper_base_url: str
    whisper_api_key: str
    whisper_model: str
    clip_min_s: int = 20
    clip_max_s: int = 45
    max_clips: int = 10


def _env(name: str, default: str | None = None) -> str:
    val = os.environ.get(name, default)
    if val is None:
        raise RuntimeError(f"missing env {name}")
    return val


def load_config() -> Config:
    job_id = _env("JOB_ID")
    callback_url = _env("CALLBACK_URL")
    callback_secret = _env("CALLBACK_SECRET")

    # Pull BYOK + job metadata from the app (never in dispatch payload).
    resp = requests.get(
        callback_url + "/config",
        headers={"authorization": f"Bearer {callback_secret}"},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()

    return Config(
        job_id=job_id,
        idempotency_key=_env("IDEMPOTENCY_KEY"),
        source_url=_env("SOURCE_URL"),
        source_name=_env("SOURCE_NAME"),
        source_bytes=int(_env("SOURCE_BYTES", "0")),
        callback_url=callback_url,
        callback_secret=callback_secret,
        upload_url=_env("UPLOAD_URL"),
        subtitles_enabled=_env("SUBTITLES_ENABLED", "false").lower() == "true",
        base_url=data["baseUrl"].rstrip("/"),
        api_key=data["apiKey"],
        chat_model=data["chatModel"],
        whisper_base_url=(data.get("whisperBaseUrl") or data["baseUrl"]).rstrip("/"),
        whisper_api_key=data.get("whisperApiKey") or data["apiKey"],
        whisper_model=data.get("whisperModel") or "whisper-large-v3",
    )