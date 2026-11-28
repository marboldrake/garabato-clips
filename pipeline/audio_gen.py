#!/usr/bin/env python3
"""Synthesize the music bed and SFX stems for a short from audio.json.

  python pipeline/audio_gen.py --work work/<slug> [--config shorts/<slug>/audio.json]

audio.json:
{
  "style": "march" | "soft" | "none",
  "bpm": 104,
  "progression": [[57, [57, 60, 64]], ...],   // root midi + chord midi
  "music_end": 14.15,                          // bed stops on the twist, drone takes over
  "drone": true,
  "sfx": [{"t": 0.6, "kind": "whoosh", "gain": 0.5}, ...]
}

Writes music.wav and sfx.wav (48 kHz mono, peak-normalised) next to voice.mp3.
The mix step sets the actual levels; this step only fixes the internal balance.
"""
import argparse
import json
import os
import wave

import numpy as np

SR = 48000


class Synth:
    def __init__(self, dur, seed=7):
        self.N = int(round(dur * SR))
        self.rng = np.random.default_rng(seed)

    # ---------- helpers ----------
    def env(self, n, a=0.005, r=0.2):
        t = np.arange(n) / SR
        return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)

    def lp(self, x, cutoff):
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / SR)
        X *= 1 / (1 + (f / cutoff) ** 4)
        return np.fft.irfft(X, len(x)).astype(np.float32)

    def hp(self, x, cutoff):
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / SR)
        X *= 1 - 1 / (1 + (f / cutoff) ** 4)
        return np.fft.irfft(X, len(x)).astype(np.float32)

    def place(self, buf, sig, t0, gain=1.0):
        i = int(t0 * SR)
        j = min(self.N, i + len(sig))
        if 0 <= i < self.N and j > i:
            buf[i:j] += sig[: j - i] * gain

    def noise(self, d):
        return self.rng.standard_normal(int(d * SR)).astype(np.float32)

    # ---------- instruments ----------
    @staticmethod
    def midi(m):
        return 440 * 2 ** ((m - 69) / 12)

    def pluck(self, f, dur=0.35, bright=0.5):
        n = int(dur * SR)
        t = np.arange(n) / SR
        s = sum((bright ** k) * np.sin(2 * np.pi * f * (k + 1) * t) / (k + 1) for k in range(6))
        return (s * self.env(n, 0.003, dur * 0.35)).astype(np.float32)

    def brass(self, fs, dur):
        n = int(dur * SR)
        t = np.arange(n) / SR
        s = np.zeros(n)
        for f in fs:
            ph = 2 * np.pi * f * t + 0.003 * np.sin(2 * np.pi * 5 * t)
            s += sum(np.sin((k + 1) * ph) / (k + 1) ** 1.3 for k in range(8))
        a = np.minimum(1, t / 0.08) * np.clip((dur - t) / 0.15, 0, 1)
        return self.lp((s * a).astype(np.float32), 1800) / max(1, len(fs))

    def pad(self, fs, dur):
        n = int(dur * SR)
        t = np.arange(n) / SR
        s = np.zeros(n)
        for i, f in enumerate(fs):
            s += np.sin(2 * np.pi * f * t + i) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.15 * t + i))
        a = np.minimum(1, t / 0.4) * np.clip((dur - t) / 0.5, 0, 1)
        return self.lp((s * a / max(1, len(fs))).astype(np.float32), 2200)

    def kick(self):
        n = int(0.35 * SR)
        t = np.arange(n) / SR
        f = 50 + 90 * np.exp(-t * 30)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)).astype(np.float32)

    def snare(self):
        n = int(0.18 * SR)
        t = np.arange(n) / SR
        s = self.rng.standard_normal(n) * np.exp(-t * 28) * 0.6 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 20) * 0.5
        return self.hp(s.astype(np.float32), 300)

    # ---------- sfx ----------
    def thunk(self, f0=90, d=0.3):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = np.sin(2 * np.pi * f0 * t * (1 + 0.6 * np.exp(-t * 40))) * np.exp(-t * 14)
        s += self.lp(self.noise(d), 1200) * np.exp(-t * 30) * 0.5
        return s.astype(np.float32)

    def rumble(self, d=2.2):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = self.lp(self.noise(d), 160) * 3 * np.minimum(1, t / 0.15) * np.exp(-t / (d * 0.45))
        return s.astype(np.float32)

    def crash(self, d=1.2):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = np.zeros(n, np.float32)
        for _ in range(14):
            g = self.thunk(self.rng.uniform(60, 160), 0.35) * self.rng.uniform(0.3, 0.9)
            i = int(self.rng.uniform(0, d * 0.6) * SR)
            j = min(n, i + len(g))
            if j > i:
                s[i:j] += g[: j - i]
        s += self.lp(self.noise(d), 2500) * np.exp(-t * 3) * 0.25
        return s

    def cuckoo(self):
        out = []
        for f, d in [(740, 0.16), (587, 0.24)]:
            n = int(d * SR)
            t = np.arange(n) / SR
            out.append(np.sin(2 * np.pi * f * t) * np.minimum(1, t / 0.01) * np.exp(-t * 6))
            out.append(np.zeros(int(0.06 * SR)))
        return np.concatenate(out).astype(np.float32)

    def scrape(self, d=0.8):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = self.noise(d) * (0.5 + 0.5 * np.sin(2 * np.pi * 13 * t)) * np.sin(np.pi * t / d)
        s = self.hp(self.lp(s, 5000), 1500)
        ring = np.sin(2 * np.pi * 1870 * t) * np.exp(-t * 3) * 0.2
        return (s * 0.6 + ring).astype(np.float32)

    def ting(self):
        n = int(1.2 * SR)
        t = np.arange(n) / SR
        s = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, k in [(2093, 4), (3136, 6), (4186, 8)])
        return (s * 0.3).astype(np.float32)

    def sting(self):
        d = 2.0
        n = int(d * SR)
        t = np.arange(n) / SR
        low = np.sin(2 * np.pi * 41 * t) * np.exp(-t * 1.5) * 1.2
        hit = self.lp(self.noise(d), 900) * np.exp(-t * 6) * 0.8
        stab = self.brass([self.midi(45), self.midi(48), self.midi(51)], 1.4)
        out = low + hit
        m = min(len(stab), n)
        out[:m] += stab[:m] * 2.2 * np.exp(-np.arange(m) / SR * 2)
        return out.astype(np.float32)

    def creak(self, d=0.6, f0=140):
        n = int(d * SR)
        t = np.arange(n) / SR
        rate = f0 * (1 + 0.35 * np.sin(2 * np.pi * 1.3 * t / d))
        ph = np.cumsum(rate) / SR
        pulses = (np.mod(ph, 1) < 0.08).astype(np.float32)
        s = self.lp(pulses * (0.6 + 0.4 * self.rng.random(n).astype(np.float32)), 2200) * np.sin(np.pi * t / d)
        return self.hp(s, 200) * 2.5

    def snap(self):
        d = 0.5
        n = int(d * SR)
        t = np.arange(n) / SR
        th = self.thunk(120, 0.4)
        th = np.pad(th, (0, max(0, n - len(th))))[:n]
        return (self.hp(self.noise(d), 800) * np.exp(-t * 18) * 1.4 + th * 0.6).astype(np.float32)

    def splash(self, d=1.0):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = self.lp(self.noise(d), 4000) * (np.exp(-t * 4) * np.minimum(1, t / 0.01))
        s += self.lp(self.noise(d), 400) * np.exp(-t * 7) * 1.5
        return s

    def whoosh(self, d=0.5):
        n = int(d * SR)
        t = np.arange(n) / SR
        return (self.lp(self.noise(d), 1500) * np.sin(np.pi * t / d) ** 2 * 0.6).astype(np.float32)

    def snore(self, d=1.1):
        n = int(d * SR)
        t = np.arange(n) / SR
        buzz = (np.mod(np.cumsum(60 + 25 * np.sin(np.pi * t / d)) / SR, 1) < 0.3).astype(np.float32)
        return (self.lp(buzz * 0.5 + self.noise(d) * 0.15, 700) * np.sin(np.pi * t / d) ** 2).astype(np.float32)

    def leaves(self, d=2.0):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = self.hp(self.lp(self.noise(d), 6000), 2500)
        return (s * (0.3 + 0.3 * np.sin(2 * np.pi * 0.7 * t) ** 2)
                * np.minimum(1, t / 0.4) * np.clip((d - t) / 0.4, 0, 1)).astype(np.float32)

    def water(self, d=2.0):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = self.lp(self.noise(d), 900) * 0.5
        s += self.hp(self.lp(self.noise(d), 3000), 1200) * 0.15 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.4 * t))
        return s

    def impact(self, d=0.6):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = np.sin(2 * np.pi * 55 * t * (1 + np.exp(-t * 18))) * np.exp(-t * 8)
        s += self.lp(self.noise(d), 300) * np.exp(-t * 12)
        return s.astype(np.float32)

    def bell(self, d=1.0):
        n = int(d * SR)
        t = np.arange(n) / SR
        return (np.sin(2 * np.pi * 880 * t) * np.exp(-t * 3) + 0.5 * np.sin(2 * np.pi * 1320 * t) * np.exp(-t * 5)).astype(np.float32)

    def pop(self, d=0.15):
        n = int(d * SR)
        t = np.arange(n) / SR
        f = 300 + 900 * np.exp(-t * 60)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 30)).astype(np.float32)

    def riser(self, d=1.5):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = self.noise(d) * (t / d) ** 2
        return self.hp(s.astype(np.float32), 800)

    def click(self, d=0.05):
        n = int(d * SR)
        t = np.arange(n) / SR
        return (self.hp(self.noise(d), 2000) * np.exp(-t * 120)).astype(np.float32)

    def murmur(self, d=2.0):
        n = int(d * SR)
        t = np.arange(n) / SR
        s = self.lp(self.noise(d), 850) * (0.45 + 0.25 * np.sin(2 * np.pi * 1.7 * t) + 0.2 * np.sin(2 * np.pi * 3.1 * t + 1))
        return (s * np.minimum(1, t / 0.5) * np.clip((d - t) / 0.6, 0, 1)).astype(np.float32)

    def pipe(self, d=0.45):
        n = int(d * SR)
        t = np.arange(n) / SR
        f = 523.25 * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * t))
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.35 * np.sin(2 * np.pi * np.cumsum(f * 2) / SR)
        breath = self.hp(self.lp(self.noise(d), 3500), 1200) * 0.12
        e = np.minimum(1, t / 0.03) * np.clip((d - t) / 0.12, 0, 1)
        return ((s * 0.5 + breath) * e).astype(np.float32)


KINDS = {
    "whoosh": lambda s, d: s.whoosh(d or 0.5),
    "thunk": lambda s, d: s.thunk(90, d or 0.3),
    "rumble": lambda s, d: s.rumble(d or 2.2),
    "crash": lambda s, d: s.crash(d or 1.2),
    "cuckoo": lambda s, d: s.cuckoo(),
    "scrape": lambda s, d: s.scrape(d or 0.8),
    "ting": lambda s, d: s.ting(),
    "sting": lambda s, d: s.sting(),
    "creak": lambda s, d: s.creak(d or 0.6),
    "snap": lambda s, d: s.snap(),
    "splash": lambda s, d: s.splash(d or 1.0),
    "snore": lambda s, d: s.snore(d or 1.1),
    "leaves": lambda s, d: s.leaves(d or 2.0),
    "water": lambda s, d: s.water(d or 2.0),
    "impact": lambda s, d: s.impact(d or 0.6),
    "bell": lambda s, d: s.bell(d or 1.0),
    "pop": lambda s, d: s.pop(),
    "riser": lambda s, d: s.riser(d or 1.5),
    "click": lambda s, d: s.click(),
    "murmur": lambda s, d: s.murmur(d or 2.0),
    "pipe": lambda s, d: s.pipe(d or 0.45),
}


def build_music(s, cfg):
    style = cfg.get("style", "march")
    music = np.zeros(s.N, np.float32)
    if style == "none":
        return music
    bpm = float(cfg.get("bpm", 104))
    beat = 60.0 / bpm
    prog = cfg.get("progression") or [[57, [57, 60, 64]], [53, [53, 57, 60]], [55, [55, 59, 62]], [52, [52, 56, 59]]]
    music_end = float(cfg.get("music_end", s.N / SR))
    bar, tt = 0, 0.0
    while tt < music_end:
        root, ch = prog[bar % len(prog)]
        if style == "march":
            s.place(music, s.brass([s.midi(m) for m in ch], beat * 4 * 0.98), tt, 0.10)
            for b in range(4):
                tb = tt + b * beat
                if tb >= music_end:
                    break
                s.place(music, s.kick() if b % 2 == 0 else s.snare(), tb, 0.55 if b % 2 == 0 else 0.32)
                s.place(music, s.pluck(s.midi(root - 12), 0.4, 0.4), tb, 0.35)
                s.place(music, s.pluck(s.midi(ch[(b + bar) % 3] + 12), 0.22, 0.6), tb + beat / 2, 0.13)
            if bar % 2 == 1:
                for k, m in enumerate([ch[0] + 12, ch[1] + 12, ch[2] + 12]):
                    s.place(music, s.brass([s.midi(m)], beat * 0.45), tt + 2 * beat + k * beat * 0.5, 0.07)
        else:  # soft
            s.place(music, s.pad([s.midi(m) for m in ch], beat * 4 * 1.0), tt, 0.16)
            s.place(music, s.pluck(s.midi(root - 12), 0.9, 0.35), tt, 0.22)
            for b in range(8):
                tb = tt + b * beat / 2
                if tb >= music_end:
                    break
                s.place(music, s.pluck(s.midi(ch[b % len(ch)] + 12), 0.3, 0.5), tb, 0.09)
        bar += 1
        tt += beat * 4
    i0 = int(max(0, (music_end - 0.08)) * SR)
    if 0 <= i0 < s.N:
        music[i0:] *= np.linspace(1, 0, s.N - i0) ** 8
    if cfg.get("drone", True) and music_end < s.N / SR:
        dn = s.N - int(music_end * SR)
        td = np.arange(dn) / SR
        drone = (np.sin(2 * np.pi * 55 * td) + 0.5 * np.sin(2 * np.pi * 82.4 * td)
                 + 0.3 * np.sin(2 * np.pi * 110.3 * td)) * np.minimum(1, td / 1.2)
        s.place(music, s.lp(drone.astype(np.float32), 600), music_end, 0.09)
    return music


def build_sfx(s, cues, dur):
    sfx = np.zeros(s.N, np.float32)
    missing = []
    for cue in cues:
        kind = cue.get("kind")
        fn = KINDS.get(kind)
        if not fn:
            missing.append(kind)
            continue
        d = cue.get("dur")
        if d == "end" or d is None and kind == "water":
            d = max(0.2, dur - float(cue.get("t", 0)))
        sig = fn(s, d)
        s.place(sfx, sig, float(cue.get("t", 0)), float(cue.get("gain", 0.6)))
    if missing:
        print(f"warning: unknown sfx kinds ignored: {sorted(set(missing))}")
    return sfx


def norm(x):
    p = float(np.max(np.abs(x))) if len(x) else 0.0
    return x / p * 0.9 if p > 1e-6 else x


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--config", default=None)
    ap.add_argument("--duration", type=float, default=None)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    plan_path = os.path.join(args.work, "plan.json")
    duration = args.duration
    if duration is None and os.path.exists(plan_path):
        duration = float(json.load(open(plan_path))["duration"])
    if duration is None:
        voice = os.path.join(args.work, "voice.mp3")
        out = __import__("subprocess").run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                            "-of", "csv=p=0", voice], capture_output=True, text=True).stdout.strip()
        duration = float(out)
    cfg = {}
    cfg_path = args.config or os.path.join(args.work, "audio.json")
    if os.path.exists(cfg_path):
        cfg = json.load(open(cfg_path))
    s = Synth(duration, args.seed)
    music = norm(build_music(s, cfg))
    sfx = norm(build_sfx(s, cfg.get("sfx", []), duration))
    write_wav(os.path.join(args.work, "music.wav"), music)
    write_wav(os.path.join(args.work, "sfx.wav"), sfx)
    print(json.dumps({"duration": round(duration, 3), "music_style": cfg.get("style", "march"),
                      "sfx_count": len(cfg.get("sfx", [])),
                      "music_peak": round(float(np.max(np.abs(music))), 3),
                      "sfx_peak": round(float(np.max(np.abs(sfx))), 3)}))


if __name__ == "__main__":
    main()
