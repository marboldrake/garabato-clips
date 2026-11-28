#!/usr/bin/env python3
"""Plan one short: voiceover, word timings, exact frame count, render shards.

  python pipeline/plan.py --short soldier-who-never-left --chunks 6

Reads the prepared work dir (pipeline/prepare.mjs), builds the voiceover if the short
only has a script/voice_plan.json, aligns timings, checks that the audio matches
story.js TOTAL, and writes plan.json used by every later step (and by CI).
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def ffprobe_dur(path):
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    if p.returncode or not p.stdout.strip():
        raise SystemExit(f"ffprobe failed on {path}: {p.stderr.strip()}")
    return float(p.stdout.strip())


def build_voice(short_dir, work, total_s, timing_dir):
    voice = os.path.join(work, "voice.mp3")
    plan_src = os.path.join(short_dir, "voice_plan.json")
    script = os.path.join(short_dir, "script.txt")
    args = [sys.executable, os.path.join(HERE, "tts.py"), "--out", voice, "--timing-dir", timing_dir]
    if os.path.exists(plan_src) and os.path.getsize(plan_src) > 2:
        args += ["--plan", plan_src, "--total", f"{total_s:.4f}"]
        if os.path.exists(script):
            args += ["--text", script]
    elif os.path.exists(script):
        args += ["--text", script]
        print("no voice_plan.json: single-take TTS, timing will be aligned afterwards")
    else:
        raise SystemExit(f"{short_dir}: needs voice.mp3, voice_plan.json or script.txt")
    print("building voiceover:", " ".join(args[1:]))
    p = subprocess.run(args, cwd=REPO)
    if p.returncode:
        raise SystemExit("tts failed")


def write_timing(work, voice, script):
    timing_dir = os.path.join(work, "timing")
    args = [sys.executable, os.path.join(HERE, "timing.py"), voice, "--out", timing_dir]
    if os.path.exists(script):
        args.append(script)
    p = subprocess.run(args, cwd=REPO)
    if p.returncode:
        raise SystemExit("timing failed (needs script.txt or whisper)")
    return timing_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--short", required=True)
    ap.add_argument("--work", default=None)
    ap.add_argument("--chunks", type=int, default=6)
    ap.add_argument("--frames", type=int, default=None, help="override the frame count (rarely needed)")
    ap.add_argument("--min-shard", type=int, default=24)
    args = ap.parse_args()

    short_dir = os.path.join(REPO, "shorts", args.short) if not os.path.isabs(args.short) else args.short
    work = os.path.abspath(args.work or os.path.join(REPO, "work", os.path.basename(short_dir)))
    info_path = os.path.join(work, "story_info.json")
    if not os.path.exists(info_path):
        raise SystemExit(f"{info_path} missing: run prepare.mjs first")
    info = json.load(open(info_path))
    fps = int(info.get("fps") or 30)
    total = int(args.frames or info["total"])
    expected = total / fps

    timing_dir = os.path.join(work, "timing")
    voice = os.path.join(work, "voice.mp3")
    if not os.path.exists(voice):
        build_voice(short_dir, work, expected, timing_dir)
    if not os.path.exists(voice):
        raise SystemExit("voiceover missing")

    if not os.path.exists(os.path.join(timing_dir, "phrases.json")):
        write_timing(work, voice, os.path.join(work, "script.txt"))

    duration = ffprobe_dur(voice)
    if duration > expected + 0.15:
        raise SystemExit(
            f"voice is {duration:.2f}s but story.js TOTAL={total} frames ({expected:.2f}s).\n"
            f"Update TOTAL in shorts/{args.short}/story.js (and the shot/camera frame numbers) "
            f"or trim the voiceover.")
    if abs(duration - expected) > 0.02:
        tmp = os.path.join(work, "voice.pad.mp3")
        p = run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-af", "apad", "-t", f"{expected:.4f}",
                 "-c:a", "libmp3lame", "-b:a", "192k", tmp])
        if p.returncode:
            raise SystemExit(p.stderr.strip())
        shutil.move(tmp, voice)
        duration = ffprobe_dur(voice)
        print(f"padded/trimmed voice to {duration:.3f}s")

    # merge timing duration with the real audio duration
    tp = os.path.join(timing_dir, "phrases.json")
    if os.path.exists(tp):
        tj = json.load(open(tp))
        tj["duration"] = round(duration, 3)
        tj["frames30"] = total
        json.dump(tj, open(tp, "w"), indent=1)

    chunks = max(1, min(args.chunks, max(1, total // args.min_shard)))
    shards = []
    for i in range(chunks):
        a = math.ceil(i * total / chunks)
        b = math.ceil((i + 1) * total / chunks) - 1
        if a <= b:
            shards.append({"i": len(shards), "start": a, "end": b, "count": b - a + 1})

    title = os.path.basename(short_dir).replace("-", " ").title()
    sc = os.path.join(short_dir, "short.json")
    if os.path.exists(sc):
        title = json.load(open(sc)).get("title", title)
    audio_cfg = {}
    if os.path.exists(os.path.join(work, "audio.json")):
        audio_cfg = json.load(open(os.path.join(work, "audio.json")))

    plan = {
        "short": args.short,
        "title": title,
        "fps": fps,
        "total": total,
        "duration": round(duration, 3),
        "voice": "voice.mp3",
        "chunks": len(shards),
        "shards": shards,
        "shots": info.get("shots", []),
        "phrases": len(json.load(open(tp)).get("phrases", [])) if os.path.exists(tp) else 0,
        "audio": {"style": audio_cfg.get("style", "none"), "sfx": len(audio_cfg.get("sfx", []))},
    }
    json.dump(plan, open(os.path.join(work, "plan.json"), "w"), indent=1)
    print(json.dumps(plan, indent=1))
    print(f"PLAN_OK {plan['short']} frames={total} shards={len(shards)}")


if __name__ == "__main__":
    main()
