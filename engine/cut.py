"""Render vertical 9:16 clips with optional burned subtitles."""
from __future__ import annotations

import os
import subprocess

from .audio import video_dimensions


def _fmt_ts(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int((t - int(t)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _write_srt(segments, start: float, end: float, path: str) -> None:
    lines = []
    n = 1
    for seg in segments:
        s, e = seg["start"], seg["end"]
        if e <= start or s >= end:
            continue
        s2, e2 = max(s, start) - start, min(e, end) - start
        lines.append(f"{n}\n{_fmt_ts(s2)} --> {_fmt_ts(e2)}\n{seg['text']}\n")
        n += 1
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def _video_filter(src: str) -> str:
    w, h = video_dimensions(src)
    if w > h:
        # Landscape/desktop: center + contain over a blurred fill background.
        return (
            "[0:v]split=2[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:5[bgblur];"
            "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[fgscaled];"
            "[bgblur][fgscaled]overlay=(W-w)/2:(H-h)/2,setsar=1"
        )
    # Portrait: fill crop.
    return "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"


def render(src: str, out: str, clip: dict, segments, subtitles: bool, workdir: str) -> None:
    start, end = clip["start"], clip["end"]
    vf = _video_filter(src)
    cmd = ["ffmpeg", "-y", "-ss", str(start), "-to", str(end), "-i", src]

    if subtitles:
        srt = os.path.join(workdir, f"clip_{clip['start']:.0f}.srt")
        _write_srt(segments, start, end, srt)
        vf += f",subtitles='{srt}'"

    cmd += [
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        out,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)