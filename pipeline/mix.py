#!/usr/bin/env python3
"""Mix voice + music + SFX with the house rule: bed at 50 % of the voice (-6 dB), SFX at or below it.

  python pipeline/mix.py --work work/<slug> [--music-ratio 0.5] [--sfx-ratio 0.5]

No ducking and no compression, only one linear gain per stem plus a peak guard, so the
voice/music ratio holds for the whole short. Writes mix_raw.wav (48 kHz mono) and prints
the measured levels so CI can verify the -6.0 dB rule.
"""
import argparse
import json
import os
import subprocess
import wave

import numpy as np

SR = 48000


def read_wav(path):
    with wave.open(path, "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() != SR:
            raise SystemExit(f"{path}: expected 48 kHz mono 16-bit")
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def gated_rms(x, frame_ms=50, gate_db=-45.0):
    fl = int(SR * frame_ms / 1000)
    n = len(x) // fl
    if n == 0:
        return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
    r = np.sqrt(np.mean(x[: n * fl].reshape(n, fl) ** 2, axis=1))
    gate = max(10 ** (gate_db / 20), float(r.max()) * 0.1)
    sel = r[r >= gate]
    if not len(sel):
        sel = r
    return float(np.sqrt(np.mean(sel ** 2)))


def db(v):
    return 20 * np.log10(max(v, 1e-9))


def fit_len(x, n):
    if len(x) >= n:
        return x[:n]
    return np.pad(x, (0, n - len(x)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--voice", default=None)
    ap.add_argument("--music-ratio", type=float, default=0.5)
    ap.add_argument("--sfx-ratio", type=float, default=0.5)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    voice_path = args.voice or os.path.join(args.work, "voice.mp3")
    voice = decode(voice_path)
    n = len(voice)
    music = fit_len(read_wav(os.path.join(args.work, "music.wav")), n)
    sfx = fit_len(read_wav(os.path.join(args.work, "sfx.wav")), n)

    vr = gated_rms(voice)
    mr = gated_rms(music)
    sr = gated_rms(sfx)
    if vr <= 1e-6:
        raise SystemExit("voice is silent - check the voiceover")

    mg = args.music_ratio * vr / max(mr, 1e-9)
    sg = args.sfx_ratio * vr / max(sr, 1e-9)
    voice_peak = float(np.max(np.abs(voice)))
    if float(np.max(np.abs(sfx))) > 1e-6:
        sg = min(sg, 0.7 * voice_peak / float(np.max(np.abs(sfx))))

    mix = voice + music * mg + sfx * sg
    peak = float(np.max(np.abs(mix)))
    guard = 0.0
    if peak > 0.98:
        guard = 0.98 / peak
        mix = mix * guard

    # de-click the head and tail
    fade = int(0.02 * SR)
    if len(mix) > 2 * fade:
        mix[:fade] *= np.linspace(0, 1, fade)
        mix[-fade:] *= np.linspace(1, 0, fade)

    out = args.out or os.path.join(args.work, "mix_raw.wav")
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())

    report = {
        "voice_rms_db": round(float(db(vr)), 2),
        "music_rms_db_rel_voice": round(float(db(mr * mg / max(vr, 1e-9))), 2),
        "sfx_rms_db_rel_voice": round(float(db(sr * sg / max(vr, 1e-9))), 2),
        "sfx_peak_vs_voice_peak": round(float(np.max(np.abs(sfx)) * sg / max(voice_peak, 1e-9)), 3),
        "music_gain": round(float(mg), 4),
        "sfx_gain": round(float(sg), 4),
        "peak_before_guard": round(peak, 3),
        "guard": round(float(guard), 4),
        "duration": round(len(mix) / SR, 3),
    }
    json.dump(report, open(os.path.join(args.work, "mix_report.json"), "w"), indent=1)
    print(json.dumps(report))
    if abs(report["music_rms_db_rel_voice"] + 6.02) > 0.5:
        raise SystemExit(f"music is not at -6 dB relative to the voice ({report['music_rms_db_rel_voice']} dB)")
    if report["sfx_rms_db_rel_voice"] > -5.0:
        raise SystemExit(f"sfx too loud relative to the voice ({report['sfx_rms_db_rel_voice']} dB)")


if __name__ == "__main__":
    main()
