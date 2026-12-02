"""Render vertical 9:16 clips with optional burned subtitles and silence removal."""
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


def _write_srt(segments, start: float, end: float, path: str, time_map=None) -> None:
    lines = []
    n = 1
    for seg in segments:
        s, e = seg["start"], seg["end"]
        if e <= start or s >= end:
            continue
        s2, e2 = max(s, start) - start, min(e, end) - start
        if time_map:
            s2, e2 = time_map(s2), time_map(e2)
        lines.append(f"{n}\n{_fmt_ts(s2)} --> {_fmt_ts(e2)}\n{seg['text']}\n")
        n += 1
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def keep_segments(start: float, end: float, silences: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Return non-silent (keep) ranges within [start, end]."""
    cuts = sorted((max(s, start), min(e, end)) for s, e in silences if e > start and s < end)
    out: list[tuple[float, float]] = []
    cur = start
    for s, e in cuts:
        if s > cur:
            out.append((cur, s))
        cur = max(cur, e)
    if cur < end:
        out.append((cur, end))
    return [(s, e) for s, e in out if e - s > 0.05]


def _orientation_filter(src: str, in_label: str, out_label: str) -> str:
    w, h = video_dimensions(src)
    if w > h:
        return (
            f"[{in_label}]split=2[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:5[bgblur];"
            "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[fgscaled];"
            f"[bgblur][fgscaled]overlay=(W-w)/2:(H-h)/2,setsar=1[{out_label}]"
        )
    return f"[{in_label}]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[{out_label}]"


def render(
    src: str,
    out: str,
    clip: dict,
    segments,
    subtitles: bool,
    workdir: str,
    silences: list[tuple[float, float]] | None = None,
) -> None:
    start, end = clip["start"], clip["end"]
    keep = keep_segments(start, end, silences or [])

    srt_path = None
    time_map = None
    if subtitles:
        srt_path = os.path.join(workdir, f"clip_{start:.0f}.srt")

    # No meaningful silence to remove: render the whole clip directly.
    if len(keep) <= 1:
        if srt_path:
            _write_srt(segments, start, end, srt_path)
        vf = _orientation_filter(src, "0:v", "vout")
        if srt_path:
            vf += f";[vout]subtitles='{srt_path}'[vfinal]"
            vout = "vfinal"
        else:
            vout = "vout"
        cmd = [
            "ffmpeg", "-y", "-ss", str(start), "-to", str(end), "-i", src,
            "-filter_complex", vf, "-map", f"[{vout}]", "-map", "0:a",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-movflags", "+faststart", out,
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return

    # Build trim+concat filter to drop silent gaps.
    parts = []
    concat_in = ""
    for i, (s, e) in enumerate(keep):
        parts.append(
            f"[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}];"
            f"[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS[a{i}]"
        )
        concat_in += f"[v{i}][a{i}]"
    n = len(keep)
    fc = ";".join(parts) + f";{concat_in}concat=n={n}:v=1:a=1[vc][ac]"

    # Map original clip-relative time -> new (silence-removed) time.
    def time_map(t: float) -> float:
        removed = 0.0
        cursor = start
        for s, e in keep:
            if t <= s:
                break
            removed += s - cursor
            cursor = e
            if t <= e:
                break
        return t - removed

    if srt_path:
        _write_srt(segments, start, end, srt_path, time_map=time_map)

    fc += ";" + _orientation_filter(src, "vc", "vout")
    vout = "vout"
    if srt_path:
        fc += f";[vout]subtitles='{srt_path}'[vfinal]"
        vout = "vfinal"

    cmd = [
        "ffmpeg", "-y", "-i", src,
        "-filter_complex", fc, "-map", f"[{vout}]", "-map", "[ac]",
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-movflags", "+faststart", out,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)