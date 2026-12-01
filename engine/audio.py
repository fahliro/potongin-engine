"""ffmpeg helpers: probe + extract mono 16kHz audio."""
from __future__ import annotations

import json
import subprocess


def duration_seconds(path: str) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            path,
        ]
    )
    return float(json.loads(out)["format"]["duration"])


def extract_audio(src: str, dest_wav: str) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            src,
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            dest_wav,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def extract_keyframes(src: str, out_dir: str, every_seconds: int = 10, max_frames: int = 20) -> list[str]:
    import os

    os.makedirs(out_dir, exist_ok=True)
    pattern = os.path.join(out_dir, "f_%03d.jpg")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            src,
            "-vf",
            f"fps=1/{every_seconds},scale=480:-1",
            "-frames:v",
            str(max_frames),
            pattern,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return sorted(
        os.path.join(out_dir, f) for f in os.listdir(out_dir) if f.startswith("f_")
    )