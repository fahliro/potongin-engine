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


def _has_audio(path: str) -> bool:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "json", path]
    )
    return len(json.loads(out).get("streams", [])) > 0


def extract_audio(src: str, dest_wav: str) -> None:
    if not _has_audio(src):
        raise RuntimeError("source has no audio track")
    proc = subprocess.run(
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
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"extract_audio failed ({proc.returncode}): {proc.stderr[-800:]}")


def video_dimensions(path: str) -> tuple[int, int]:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            path,
        ]
    )
    s = json.loads(out)["streams"][0]
    return int(s["width"]), int(s["height"])


def silence_intervals(path: str, thresh: str = "-25dB", min_sil: float = 0.2) -> list[tuple[float, float]]:
    """Return list of (start, end) silence intervals via ffmpeg silencedetect."""
    import re

    proc = subprocess.run(
        [
            "ffmpeg",
            "-i",
            path,
            "-af",
            f"silencedetect=noise={thresh}:d={min_sil}",
            "-f",
            "null",
            "-",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    starts: list[float] = []
    out: list[tuple[float, float]] = []
    for line in proc.stderr.splitlines():
        m = re.search(r"silence_start:\s*([0-9.]+)", line)
        if m:
            starts.append(float(m.group(1)))
        m = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m and starts:
            out.append((starts.pop(), float(m.group(1))))
    return out


def snap_to_silence(t: float, silences: list[tuple[float, float]], tol: float = 1.0) -> float:
    """Move timestamp t to the nearest silence edge within tol seconds."""
    best = t
    best_d = tol
    for s, e in silences:
        for edge in (s, e):
            d = abs(edge - t)
            if d < best_d:
                best_d = d
                best = edge
    return best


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