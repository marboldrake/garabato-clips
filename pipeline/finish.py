#!/usr/bin/env python3
"""Encode the finished MP4, measure loudness, and run freeze/black QA.

  python pipeline/finish.py --work work/<slug> [--outdir out]

Requires frames/f%04d.jpg, mix_raw.wav and plan.json in the work dir.
Writes out/<slug>.mp4, out/qa_sheet.jpg and out/summary.json.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def slugify(s):
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s or "short"


def loudnorm_two_pass(src, dst):
    """Measure then apply linear loudnorm so the master really lands on -14 LUFS."""
    p = run(["ffmpeg", "-hide_banner", "-i", src, "-af",
             "loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr, re.S)
    if m:
        try:
            j = json.loads(m.group(0))
            af = ("loudnorm=I=-14:TP=-1.5:LRA=7:"
                  f"measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
                  f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:"
                  f"offset={j['target_offset']}:linear=true,apad=pad_dur=0.1")
            p2 = run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", af,
                      "-ar", "48000", "-ac", "2", dst])
            if p2.returncode == 0:
                return
        except (KeyError, ValueError, json.JSONDecodeError):
            pass
    p = run(["ffmpeg", "-v", "error", "-y", "-i", src,
             "-af", "loudnorm=I=-14:TP=-1.5:LRA=7,apad=pad_dur=0.1", "-ar", "48000", "-ac", "2", dst])
    if p.returncode:
        raise SystemExit(f"loudnorm failed: {p.stderr.strip()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--title", default=None)
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--strict", action="store_true", help="fail on frozen/black spans")
    args = ap.parse_args()

    work = os.path.abspath(args.work)
    plan = json.load(open(os.path.join(work, "plan.json")))
    total = int(plan["total"])
    fps = int(plan["fps"])
    frames_dir = os.path.join(work, "frames")
    missing = [f for f in range(total) if not os.path.exists(os.path.join(frames_dir, f"f{f:04d}.jpg"))]
    if missing:
        preview = ", ".join(str(f) for f in missing[:12])
        raise SystemExit(f"{len(missing)} frames missing (first: {preview}). Re-run the render shards.")

    outdir = os.path.abspath(args.outdir or os.path.join(REPO, "out"))
    os.makedirs(outdir, exist_ok=True)
    title = args.title or plan.get("title") or plan["short"]
    slug = slugify(plan["short"])
    mp4 = os.path.join(outdir, f"{slug}.mp4")

    loudnorm_two_pass(os.path.join(work, "mix_raw.wav"), os.path.join(work, "mix.wav"))

    p = run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-start_number", "0",
             "-i", os.path.join(frames_dir, "f%04d.jpg"),
             "-i", os.path.join(work, "mix.wav"),
             "-map", "0:v:0", "-map", "1:a:0",
             "-c:v", "libx264", "-preset", "slow", "-crf", str(args.crf), "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
             "-metadata", f"title={title}", mp4])
    if p.returncode:
        raise SystemExit(f"encode failed: {p.stderr.strip()}")

    probe = run(["ffprobe", "-v", "error", "-show_entries",
                 "format=duration,size:stream=codec_name,width,height,r_frame_rate,nb_frames",
                 "-of", "json", mp4])
    info = json.loads(probe.stdout or "{}")
    dur = float(info.get("format", {}).get("duration", 0))

    qa = run(["ffmpeg", "-hide_banner", "-i", mp4, "-vf", "freezedetect=n=0.0005:d=0.4,blackdetect=d=0.05",
              "-an", "-f", "null", "-"])
    freezes = re.findall(r"freeze_start: ([\d.]+)", qa.stderr)
    blacks = re.findall(r"black_start: ([\d.]+)", qa.stderr)

    loud = run(["ffmpeg", "-hide_banner", "-i", mp4, "-af", "ebur128", "-f", "null", "-"])
    m = re.findall(r"^\s+I:\s+(-?[\d.]+) LUFS", loud.stderr, re.M)
    lufs = float(m[-1]) if m else None

    sheet = os.path.join(outdir, "qa_sheet.jpg")
    run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-vf", "fps=2,scale=180:-1,tile=10x4",
         "-frames:v", "1", sheet])

    summary = {
        "title": title,
        "file": mp4,
        "bytes": os.path.getsize(mp4),
        "duration_s": round(dur, 3),
        "frames_expected": total,
        "fps": fps,
        "integrated_lufs": lufs,
        "freeze_starts": freezes,
        "black_starts": blacks,
        "streams": info.get("streams", []),
        "qa_sheet": sheet,
    }
    json.dump(summary, open(os.path.join(outdir, "summary.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))
    if args.strict and (freezes or blacks):
        raise SystemExit(f"QA failed: {len(freezes)} frozen and {len(blacks)} black spans")
    if lufs is not None and abs(lufs + 14) > 1.5:
        print(f"warning: integrated loudness {lufs} LUFS (target -14)")
    print(f"OK {mp4}")


if __name__ == "__main__":
    main()
