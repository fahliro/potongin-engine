from engine import callback
from engine.llm import _normalize
from engine.log import redact


class Cfg:
    clip_min_s = 20
    clip_max_s = 45
    max_clips = 10


def test_normalize_clamps_and_drops_overlaps():
    raw = [
        {"start": 0, "end": 5, "hook": "a", "caption": "b"},
        {"start": 10, "end": 100, "hook": "c", "caption": "d"},
        {"start": 12, "end": 20, "hook": "e", "caption": "f"},
    ]
    out = _normalize(raw, 200, Cfg())
    assert out[0]["end"] - out[0]["start"] >= 20
    assert out[1]["start"] >= out[0]["end"]
    assert len(out) == 2


def test_sign_is_base64url_without_padding():
    sig = callback._sign("secret", "job_1.{}")
    assert "=" not in sig
    assert sig == callback._sign("secret", "job_1.{}")


def test_redact_masks_tokens():
    assert "sk-abc" not in redact("key sk-abcdef123456")
    assert "Bearer" not in redact("Authorization: Bearer xyztoken")