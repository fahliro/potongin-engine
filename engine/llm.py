"""Unified LLM highlight selection: multimodal first, text-only fallback."""
from __future__ import annotations

import base64
import json
import re

import requests

from .log import log

SYSTEM = (
    "You are a viral short-form video editor. Given a transcript (and optionally "
    "keyframes), pick the most engaging moments to cut into vertical clips. "
    "Return ONLY a JSON array. Each item: "
    '{"start": <seconds>, "end": <seconds>, "hook": <short catchy English title>, '
    '"caption": <English social caption with 2-4 hashtags>}. '
    f"Clips must be {20}-{45}s, at most {10}, non-overlapping, within the video duration."
)


def _chat(cfg, content) -> str:
    resp = requests.post(
        f"{cfg.base_url}/chat/completions",
        headers={"authorization": f"Bearer {cfg.api_key}"},
        json={
            "model": cfg.chat_model,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": content},
            ],
            "temperature": 0.4,
        },
        timeout=180,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _extract_json(text: str):
    m = re.search(r"\[.*\]", text, re.DOTALL)
    if not m:
        raise ValueError("no JSON array in LLM output")
    return json.loads(m.group(0))


def _normalize(raw, duration: float, cfg) -> list[dict]:
    clips: list[dict] = []
    for item in raw:
        try:
            start = float(item["start"])
            end = float(item["end"])
            hook = str(item["hook"]).strip()[:120]
            caption = str(item["caption"]).strip()[:600]
        except (KeyError, TypeError, ValueError):
            continue
        if end <= start:
            continue
        if end - start < cfg.clip_min_s:
            end = min(duration, start + cfg.clip_min_s)
        if end - start > cfg.clip_max_s:
            end = start + cfg.clip_max_s
        if end <= start or start >= duration:
            continue
        clips.append({"start": start, "end": min(end, duration), "hook": hook, "caption": caption})

    clips.sort(key=lambda c: c["start"])
    out: list[dict] = []
    for c in clips:
        if out and c["start"] < out[-1]["end"]:
            continue
        out.append(c)
        if len(out) >= cfg.max_clips:
            break
    return out


def highlight(cfg, transcript: dict, frames: list[str]) -> list[dict]:
    duration = float(transcript.get("duration") or 0)
    lines = "\n".join(f"[{s['start']:.1f}-{s['end']:.1f}] {s['text']}" for s in transcript["segments"])
    text_prompt = f"Duration: {duration:.1f}s\nTranscript:\n{lines}"

    try:
        content = [{"type": "text", "text": text_prompt}]
        for fp in frames[:20]:
            with open(fp, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
        raw = _chat(cfg, content)
        clips = _normalize(_extract_json(raw), duration, cfg)
        if clips:
            log("highlight", f"multimodal ok ({len(clips)} clips)")
            return clips
        log("highlight", "multimodal returned no clips, falling back")
    except Exception as e:  # noqa: BLE001
        log("highlight", f"multimodal failed: {type(e).__name__}")

    raw = _chat(cfg, text_prompt)
    clips = _normalize(_extract_json(raw), duration, cfg)
    if not clips:
        raise RuntimeError("no highlights found")
    log("highlight", f"text-only ok ({len(clips)} clips)")
    return clips