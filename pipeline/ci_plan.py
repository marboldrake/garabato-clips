#!/usr/bin/env python3
"""CI entry point: resolve which shorts to build, prepare/plan them, emit job matrices.

  python pipeline/ci_plan.py --mode full --chunks 6 [--short slug] [--event push]

Writes GitHub Actions outputs (when GITHUB_OUTPUT is set):
  mode    full | stills
  shorts  JSON [{short,title,total,chunks}]
  matrix  JSON [{short,shard,start,end,total,title}]   (full mode)
  stills  JSON [{short,title,frames}]                  (stills mode)
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def out(key, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")
    print(f"{key}={value}")


def run(cmd):
    print("$", " ".join(cmd))
    p = subprocess.run(cmd, cwd=REPO)
    if p.returncode:
        raise SystemExit(f"failed: {' '.join(cmd)}")


def all_shorts():
    root = os.path.join(REPO, "shorts")
    return sorted(d for d in os.listdir(root)
                  if os.path.exists(os.path.join(root, d, "story.js")))


def changed_shorts(base=""):
    if base and set(base) != {"0"}:
        rng = [f"{base}..HEAD"]
    else:
        rng = ["HEAD^", "HEAD"]
    p = subprocess.run(["git", "diff", "--name-only", *rng], cwd=REPO,
                       capture_output=True, text=True)
    files = p.stdout.splitlines() if p.returncode == 0 else []
    dirs = sorted({f.split("/")[1] for f in files if f.startswith("shorts/") and len(f.split("/")) > 2})
    return [d for d in dirs if os.path.exists(os.path.join(REPO, "shorts", d, "story.js"))]


def empty_outputs(mode):
    out("mode", mode)
    out("skip", "true")
    out("shorts", "[]")
    out("matrix", json.dumps([{"short": "none", "shard": 0, "start": 0, "end": 0,
                               "total": 0, "title": ""}], separators=(",", ":")))
    out("stills", json.dumps([{"short": "none", "title": "", "frames": [0]}], separators=(",", ":")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--short", default="")
    ap.add_argument("--mode", default="full", choices=["full", "stills"])
    ap.add_argument("--chunks", type=int, default=6)
    ap.add_argument("--event", default="workflow_dispatch")
    ap.add_argument("--base", default="", help="commit before the push (github.event.before)")
    args = ap.parse_args()

    if args.short:
        shorts = [args.short]
    elif args.event == "push":
        shorts = changed_shorts(args.base)
        if not shorts:
            print("push changed no short folder: nothing to render")
            empty_outputs(args.mode)
            return
    else:
        shorts = all_shorts()
    if not shorts:
        raise SystemExit("no shorts found under shorts/*/story.js")

    print(f"rendering {args.mode}: {', '.join(shorts)}")
    out("mode", args.mode)

    rows, stills, summary = [], [], []
    for s in shorts:
        work = os.path.join("work", s)
        run(["node", "pipeline/prepare.mjs", "--short", f"shorts/{s}", "--work", work])
        info = json.load(open(os.path.join(REPO, work, "story_info.json")))
        title = s.replace("-", " ").title()
        sc = os.path.join(REPO, "shorts", s, "short.json")
        if os.path.exists(sc):
            title = json.load(open(sc)).get("title", title)
        if args.mode == "stills":
            frames = []
            for sh in info["shots"]:
                for f in (sh["a"] + 2, sh["mid"], max(sh["a"] + 2, sh["b"] - 2)):
                    if f not in frames:
                        frames.append(f)
            stills.append({"short": s, "title": title, "frames": frames})
            summary.append({"short": s, "title": title, "total": info["total"]})
            continue
        run([sys.executable, "pipeline/plan.py", "--short", s, "--work", work,
             "--chunks", str(args.chunks)])
        plan = json.load(open(os.path.join(REPO, work, "plan.json")))
        for sh in plan["shards"]:
            rows.append({"short": s, "shard": sh["i"], "start": sh["start"], "end": sh["end"],
                         "total": plan["total"], "title": plan["title"]})
        summary.append({"short": s, "title": plan["title"], "total": plan["total"],
                        "duration": plan["duration"], "chunks": plan["chunks"]})

    out("skip", "false")
    out("shorts", json.dumps(summary, separators=(",", ":")))
    if args.mode == "stills":
        out("stills", json.dumps(stills, separators=(",", ":")))
        # placeholder so the matrix expansion is valid; the job is gated on mode
        out("matrix", json.dumps([{"short": "none", "shard": 0, "start": 0, "end": 0,
                                   "total": 0, "title": ""}], separators=(",", ":")))
    else:
        out("matrix", json.dumps(rows, separators=(",", ":")))
        out("stills", json.dumps([{"short": "none", "title": "", "frames": [0]}], separators=(",", ":")))
    print(f"planned {len(summary)} short(s), {len(rows)} frame shard(s)")


if __name__ == "__main__":
    main()
