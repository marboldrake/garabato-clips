#!/usr/bin/env python3
"""Create a voiceover for a short: one take, or per-phrase clips placed on a known timeline.

  python pipeline/tts.py --short shorts/<slug> --out work/<slug>/voice.mp3
  python pipeline/tts.py --plan shorts/x/voice_plan.json --text shorts/x/script.txt --out voice.mp3

Engines
  edge  Microsoft Edge neural voices through `edge-tts` (natural, needs network, used in CI)
  sapi  Windows System.Speech (offline fallback for local previews)
  auto  edge if importable, else sapi on Windows

With --plan the timings are exact: every phrase is synthesized separately, fitted into
its slot (speed-up / atempo, never stretched) and written at its start time, so the
story.js frame timings stay valid. timing/phrases.json and timing/words.json are
written next to the output, so the alignment step is deterministic.
"""
import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave

SR = 48000
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _tmp_root():
    d = os.path.join(REPO, ".tmp")
    os.makedirs(d, exist_ok=True)
    return d


def make_tmpdir(prefix="tts_"):
    # 0755 on purpose: the sandbox denies writes inside 0700 dirs on this machine.
    root = _tmp_root()
    for i in range(1000):
        d = os.path.join(root, f"{prefix}{os.getpid()}_{i}")
        try:
            os.mkdir(d, 0o755)
            return d
        except FileExistsError:
            continue
    raise RuntimeError("cannot create temp dir")


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def ffprobe_dur(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout.strip()
    return float(out) if out else 0.0


def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True).stdout
    import numpy as np
    return np.frombuffer(raw, np.float32).copy()


def encode(raw, path):
    import numpy as np
    pcm = (np.clip(raw, -1, 1) * 32767).astype(np.int16).tobytes()
    proc = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1",
                           "-i", "-", "-c:a", "libmp3lame", "-b:a", "192k", path],
                          input=pcm, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace"))


def trim_silence(src, dst):
    af = ("silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,"
          "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse")
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", af, "-ac", "1", "-ar", str(SR), dst],
                       capture_output=True, text=True)
    if p.returncode or not os.path.exists(dst):
        shutil.copyfile(src, dst)


def atempo(src, dst, ratio):
    # ffmpeg atempo accepts 0.5..2.0 per filter; chain for bigger ratios
    filters = []
    r = ratio
    while r > 2.0:
        filters.append("atempo=2.0")
        r /= 2.0
    filters.append(f"atempo={r:.4f}")
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-filter:a", ",".join(filters),
                        "-ac", "1", "-ar", str(SR), dst], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip())


# ---------------- engines ----------------
class EdgeEngine:
    name = "edge"
    variable_rate = True

    def __init__(self, voice):
        self.voice = voice or "en-US-GuyNeural"

    def available(self):
        try:
            import edge_tts  # noqa: F401
            return True
        except Exception:
            return False

    def synth(self, text, speed, out):
        import edge_tts
        rate = int(round((speed - 1.0) * 100))
        rate = max(-40, min(80, rate))
        last = None
        for attempt in range(3):
            try:
                async def go():
                    com = edge_tts.Communicate(text, self.voice, rate=f"{rate:+d}%")
                    await com.save(out)
                asyncio.run(go())
                if os.path.getsize(out) > 1000:
                    return
                raise RuntimeError("empty audio")
            except Exception as e:  # network hiccups
                last = e
                time.sleep(2 + attempt * 3)
        raise RuntimeError(f"edge-tts failed: {last}")


class SapiEngine:
    name = "sapi"
    variable_rate = True
    rate_min, rate_max = -10, 10

    def __init__(self, voice):
        self.voice = voice or "Microsoft Zira Desktop"

    def available(self):
        return sys.platform == "win32" and shutil.which("powershell") is not None

    def synth(self, text, speed, out):
        rate = int(round((speed - 1.0) * 12))
        rate = max(-10, min(10, rate))
        ps = (
            "Add-Type -AssemblyName System.Speech;"
            "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            "try{$s.SelectVoice($env:TTS_VOICE)}catch{};"
            f"$s.Rate={rate};"
            "$s.SetOutputToWaveFile($env:TTS_OUT);"
            "$s.Speak($env:TTS_TEXT);"
            "$s.Dispose()"
        )
        env = dict(os.environ, TTS_TEXT=text, TTS_OUT=out, TTS_VOICE=self.voice)
        p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, env=env)
        if p.returncode or not os.path.exists(out):
            raise RuntimeError(f"sapi failed: {p.stderr.strip()}")


class GttsEngine:
    """Google Translate TTS: natural enough for local previews, no key, 200 chars per request."""
    name = "gtts"
    variable_rate = False

    def __init__(self, voice=None):
        self.lang = (voice or "en").split("-")[0] if voice and len(voice) == 5 else "en"

    def available(self):
        try:
            import urllib.request  # noqa: F401
            return True
        except Exception:
            return False

    def synth(self, text, speed, out):
        import urllib.parse
        import urllib.request
        words, chunks, cur = text.split(), [], ""
        for w in words:
            if len(cur) + len(w) + 1 > 180:
                chunks.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}".strip()
        if cur:
            chunks.append(cur)
        data = b""
        for c in chunks:
            url = ("https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl="
                   + self.lang + "&q=" + urllib.parse.quote(c))
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data += urllib.request.urlopen(req, timeout=40).read()
        if len(data) < 500:
            raise RuntimeError("gtts returned an empty clip")
        open(out, "wb").write(data)


def pick_engine(requested, voice):
    engines = {"edge": EdgeEngine, "gtts": GttsEngine, "sapi": SapiEngine}
    if requested != "auto":
        eng = engines[requested](voice)
        if not eng.available():
            raise SystemExit(f"engine {requested} is not available here")
        return eng
    for cls in (EdgeEngine, GttsEngine, SapiEngine):
        eng = cls(voice)
        if eng.available():
            if eng.name != "edge":
                print(f"edge-tts not installed; using {eng.name} (preview voice)")
            return eng
    raise SystemExit("no TTS engine available: pip install edge-tts")


# ---------------- text helpers ----------------
def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and n > 1 and not w.endswith("le"):
        n -= 1
    return max(1, n)


def sentences(script):
    text = re.sub(r"\s+", " ", script.replace("\n", " ")).strip()
    parts = re.findall(r"[^.!?]+[.!?]+[\"']?|[^.!?]+$", text)
    return [p.strip() for p in parts if p.strip()]


def synth_fit(engine, text, out, slot, tmpdir, tag):
    """Synthesize `text` and make it fit in `slot` seconds. Never stretches."""
    raw = os.path.join(tmpdir, f"{tag}.raw")
    trimmed = os.path.join(tmpdir, f"{tag}.wav")
    speed = 1.0
    engine.synth(text, speed, raw)
    trim_silence(raw, trimmed)
    d = ffprobe_dur(trimmed)
    tries = 0
    while getattr(engine, "variable_rate", True) and d > slot - 0.02 and tries < 3:
        speed = min(1.9, max(speed * 1.1, speed * (d / max(slot - 0.02, 0.2))))
        engine.synth(text, speed, raw)
        trim_silence(raw, trimmed)
        d = ffprobe_dur(trimmed)
        tries += 1
    if d > slot - 0.02:
        fitted = os.path.join(tmpdir, f"{tag}.fit.wav")
        atempo(trimmed, fitted, d / max(slot - 0.02, 0.2))
        trimmed, d = fitted, ffprobe_dur(fitted)
    return trimmed, d, speed


def write_timing(outdir, phrases, words, duration, source):
    os.makedirs(outdir, exist_ok=True)
    json.dump(words, open(os.path.join(outdir, "words.json"), "w"), indent=1)
    json.dump({"duration": duration, "frames30": int(round(duration * 30)), "source": source,
               "segments": [[p["s"], p["e"]] for p in phrases], "phrases": phrases},
              open(os.path.join(outdir, "phrases.json"), "w"), indent=1)


def build_planned(engine, phrases_cfg, total, tmpdir):
    import numpy as np
    n_total = int(round(total * SR))
    buf = np.zeros(n_total, np.float32)
    phrases, words = [], []
    for i, ph in enumerate(phrases_cfg):
        start = float(ph["t"])
        end_slot = float(phrases_cfg[i + 1]["t"]) if i + 1 < len(phrases_cfg) else total
        slot = max(0.25, end_slot - start - 0.03)
        wav, dur, speed = synth_fit(engine, ph["text"], os.path.join(tmpdir, f"p{i}"), slot, tmpdir, f"p{i}")
        seg = decode(wav)
        i0 = int(round(start * SR))
        if i0 + len(seg) > n_total:
            seg = seg[: max(0, n_total - i0)]
        buf[i0:i0 + len(seg)] += seg
        dur = len(seg) / SR
        phrases.append({"text": ph["text"], "s": round(start, 3), "e": round(start + dur, 3)})
        ws = ph["text"].split()
        syl = [syllables(w) for w in ws]
        tot_syl = sum(syl)
        tt = start
        for w, s_ in zip(ws, syl):
            d = dur * s_ / tot_syl
            words.append({"w": w, "s": round(tt, 3), "e": round(tt + d, 3)})
            tt += d
        print(f"phrase {i + 1}/{len(phrases_cfg)} t={start:6.2f} dur={dur:5.2f} speed={speed:4.2f} {ph['text'][:60]}")
    return buf, phrases, words


def build_flat(engine, text, tmpdir):
    raw = os.path.join(tmpdir, "full.raw")
    engine.synth(re.sub(r"\s+", " ", text.replace("\n", " ")).strip(), 1.0, raw)
    trimmed = os.path.join(tmpdir, "full.wav")
    trim_silence(raw, trimmed)
    return decode(trimmed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan")
    ap.add_argument("--text")
    ap.add_argument("--out", required=True)
    ap.add_argument("--engine", default="auto", choices=["auto", "edge", "gtts", "sapi"])
    ap.add_argument("--voice", default=None)
    ap.add_argument("--total", type=float, default=None, help="target duration in seconds")
    ap.add_argument("--timing-dir", default=None)
    args = ap.parse_args()

    plan = None
    if args.plan:
        plan = json.load(open(args.plan))
    if not plan and not args.text:
        raise SystemExit("need --plan or --text")
    text = open(args.text).read() if args.text else None

    voice = args.voice or (plan or {}).get("voice")
    engine = pick_engine(args.engine, voice)

    total = args.total or (plan or {}).get("total")
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    tmpdir = make_tmpdir()
    try:
        if plan:
            phrases_cfg = plan["phrases"]
            if total is None:
                total = float(phrases_cfg[-1]["t"]) + 3.0
            try:
                buf, phrases, words = build_planned(engine, phrases_cfg, total, tmpdir)
            except Exception as e:
                if args.engine != "auto" or engine.name == "gtts":
                    raise
                print(f"{engine.name} failed ({e}); retrying every phrase with gtts")
                engine = GttsEngine(voice)
                buf, phrases, words = build_planned(engine, phrases_cfg, total, tmpdir)
            encode(buf, out)
            write_timing(args.timing_dir or os.path.join(os.path.dirname(out), "timing"),
                         phrases, words, total, f"tts-plan({engine.name})")
            print(f"wrote {out} ({total:.2f}s) using {engine.name}")
        else:
            body = text if text else ""
            if not body.strip():
                raise SystemExit("empty script")
            try:
                pcm = build_flat(engine, body, tmpdir)
            except Exception as e:
                if args.engine != "auto" or engine.name == "gtts":
                    raise
                print(f"{engine.name} failed ({e}); retrying with gtts")
                engine = GttsEngine(voice)
                pcm = build_flat(engine, body, tmpdir)
            encode(pcm, out)
            print(f"wrote {out} ({len(pcm) / SR:.2f}s) using {engine.name}")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
