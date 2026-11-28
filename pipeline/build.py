#!/usr/bin/env python3
"""Run the whole pipeline locally (CI runs the same steps as separate jobs).

  python pipeline/build.py --short soldier-who-never-left --chunks 4
  python pipeline/build.py --short soldier-who-never-left --stills      # look check only

Steps: prepare.mjs -> plan.py (voice + timings) -> render.mjs -> audio_gen.py -> mix.py -> finish.py
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def step(name, cmd, cwd=REPO, env=None):
    print(f"\n=== {name} ===\n$ {' '.join(cmd)}")
    t0 = time.time()
    p = subprocess.run(cmd, cwd=cwd, env=env)
    if p.returncode:
        raise SystemExit(f"{name} failed with exit code {p.returncode}")
    print(f"--- {name} ok in {time.time() - t0:.1f}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--short", required=True)
    ap.add_argument("--chunks", type=int, default=6)
    ap.add_argument("--quality", default="0.96")
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--skip-audio", action="store_true")
    args = ap.parse_args()

    work = os.path.join(REPO, "work", args.short)
    os.makedirs(work, exist_ok=True)
    step("prepare", ["node", os.path.join(HERE, "prepare.mjs"),
                     "--short", os.path.join("shorts", args.short), "--work", os.path.join("work", args.short)])
    step("plan", [sys.executable, os.path.join(HERE, "plan.py"), "--short", args.short,
                  "--work", work, "--chunks", str(args.chunks)])
    plan = json.load(open(os.path.join(work, "plan.json")))

    env = dict(os.environ, WEB=os.path.join(work, "web"), HEADLESS=os.environ.get("HEADLESS", "1"))
    if args.stills:
        frames = []
        for s in plan["shots"]:
            for f in (s["a"] + 2, s["mid"], max(s["a"] + 2, s["b"] - 2)):
                if f not in frames:
                    frames.append(f)
        stills = os.path.join(work, "stills")
        step("stills", ["node", os.path.join(HERE, "render.mjs"), stills,
                        ",".join(str(f) for f in frames), "1", args.quality], cwd=work, env=env)
        sheet = os.path.join(REPO, "out", f"{args.short}-stills.jpg")
        os.makedirs(os.path.dirname(sheet), exist_ok=True)
        step("sheet", [sys.executable, os.path.join(HERE, "sheet.py"), stills, sheet, "4"])
        print(f"\nlook check: {sheet}")
        return

    if not args.skip_render:
        frames_dir = os.path.join(work, "frames")
        render_env = dict(env, RESUME="1")
        for shard in plan["shards"]:
            step(f"render shard {shard['i']} ({shard['start']}-{shard['end']})",
                 ["node", os.path.join(HERE, "render.mjs"), frames_dir,
                  f"{shard['start']}-{shard['end']}", "1", args.quality], cwd=work, env=render_env)

    if not args.skip_audio:
        step("audio", [sys.executable, os.path.join(HERE, "audio_gen.py"), "--work", work])
        step("mix", [sys.executable, os.path.join(HERE, "mix.py"), "--work", work])
    step("finish", [sys.executable, os.path.join(HERE, "finish.py"), "--work", work])
    print("\nDONE")


if __name__ == "__main__":
    main()
