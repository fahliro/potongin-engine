"""OpenAI-compatible Whisper transcription."""
from __future__ import annotations

import requests

from .log import log


def transcribe(cfg, audio_path: str) -> dict:
    log("transcribe", f"model={cfg.whisper_model}")
    with open(audio_path, "rb") as f:
        resp = requests.post(
            f"{cfg.whisper_base_url}/audio/transcriptions",
            headers={"authorization": f"Bearer {cfg.whisper_api_key}"},
            data={"model": cfg.whisper_model, "response_format": "verbose_json"},
            files={"file": (audio_path.split("/")[-1], f, "audio/wav")},
            timeout=600,
        )
    resp.raise_for_status()
    data = resp.json()
    segments = [
        {"start": s["start"], "end": s["end"], "text": s["text"].strip()}
        for s in data.get("segments", [])
    ]
    return {
        "language": data.get("language", "unknown"),
        "duration": data.get("duration", 0),
        "segments": segments,
        "text": data.get("text", ""),
    }