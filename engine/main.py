"""potongin engine — orchestrator."""
from __future__ import annotations

import os
import tempfile
import time

from . import audio, callback, cut, download, llm, transcribe, upload
from .config import CONTRACT_VERSION, load_config
from .log import log


def _err_code(exc: Exception) -> str:
    name = type(exc).__name__
    msg = str(exc).lower()
    if "rate" in msg:
        return "llm_rate_limit"
    if "auth" in msg or "401" in msg or "403" in msg:
        return "llm_auth"
    if "json" in msg:
        return "llm_bad_json"
    if name == "HTTPError":
        return "unknown"
    return "unknown"


def main() -> None:
    cfg = load_config()
    started = time.time()
    timings: dict[str, float] = {}
    work = tempfile.mkdtemp(prefix="potongin_")
    src = os.path.join(work, "source.mp4")

    try:
        t = time.time()
        download.download(cfg.source_url, src)
        timings["download_s"] = round(time.time() - t, 2)

        duration = audio.duration_seconds(src)

        wav = os.path.join(work, "audio.wav")
        audio.extract_audio(src, wav)

        t = time.time()
        tr = transcribe.transcribe(cfg, wav)
        timings["transcribe_s"] = round(time.time() - t, 2)

        frames = audio.extract_keyframes(src, os.path.join(work, "frames"))

        silences = audio.silence_intervals(src)
        log("main", f"silences detected: {len(silences)}")

        t = time.time()
        clips = llm.highlight(cfg, tr, frames)
        timings["highlight_s"] = round(time.time() - t, 2)

        for clip in clips:
            orig_start, orig_end = clip["start"], clip["end"]
            clip["start"] = max(0.0, audio.snap_to_silence(clip["start"], silences))
            clip["end"] = min(duration, audio.snap_to_silence(clip["end"], silences))
            log("main", f"snap clip {clip['start']:.2f}-{clip['end']:.2f} (was {orig_start:.2f}-{orig_end:.2f})")

        results = []
        for i, clip in enumerate(clips):
            out = os.path.join(work, f"clip_{i}.mp4")
            t = time.time()
            cut.render(src, out, clip, tr["segments"], cfg.subtitles_enabled, work, silences)
            timings["render_s"] = round(timings.get("render_s", 0) + (time.time() - t), 2)
            up = upload.upload(cfg, i, out)
            results.append({"idx": i, **clip, **up})

        timings["total_s"] = round(time.time() - started, 2)
        callback.send(
            cfg,
            {
                "contract_version": CONTRACT_VERSION,
                "job_id": cfg.job_id,
                "status": "done",
                "result": {
                    "clips": results,
                    "source_duration_seconds": duration,
                    "source_language": tr.get("language", "unknown"),
                    "timings": timings,
                    "usage": {"audio_seconds": duration},
                },
                "engine_version": CONTRACT_VERSION,
                "runner": {"os": "ubuntu-latest", "python": os.sys.version.split()[0]},
                "finished_at": int(time.time()),
            },
        )
        log("main", "job done")
    except Exception as exc:  # noqa: BLE001
        log("error", f"{type(exc).__name__}: {exc}")
        try:
            callback.send(
                cfg,
                {
                    "contract_version": CONTRACT_VERSION,
                    "job_id": cfg.job_id,
                    "status": "failed",
                    "error": {
                        "code": _err_code(exc),
                        "message": str(exc)[:2000],
                        "step": "unknown",
                    },
                    "finished_at": int(time.time()),
                },
            )
        except Exception:  # noqa: BLE001
            log("callback", "failed to send error callback")
        raise SystemExit(1)


if __name__ == "__main__":
    main()