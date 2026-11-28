# Garabato Clips

[![Render short](https://github.com/marboldrake/garabato-clips/actions/workflows/render.yml/badge.svg)](https://github.com/marboldrake/garabato-clips/actions/workflows/render.yml)

Cartoon shorts generated end to end, rendered in GitHub Actions.

<img src="docs/preview.jpg" alt="The Soldier Who Never Left - four frames" width="300">

**script → voiceover → 1080×1920 MP4 with music and SFX**, all from a Git push. The heavy
work (592 zero-GPU WebGL frames per 20 s short) runs as parallel GitHub Actions jobs, so
nothing needs to run on your machine except editing a script.

```
shorts/<slug>/            script.txt, story.js, audio.json, voice_plan.json (optional)
        │
        ▼  plan job (ubuntu)
   voice (edge-tts) → word timings → frame count check → N shards
        │
        ├──────────────┬──────────────┬──────────────┐
        ▼              ▼              ▼              ▼
   frames job 0    frames job 1   frames job 2   … (matrix, ~100 frames each)
        └──────────────┴──────────────┴──────────────┘
                       ▼  assemble job
        music + SFX (numpy synths) → mix (music at −6 dB) → H.264 → QA → artifact + release
```

Everything is deterministic: same script and timing in, same MP4 out.

## En español (resumen rápido)

- **Todo se renderiza en GitHub**: pestaña *Actions* → **Render short** → *Run workflow*.
  `mode: stills` genera una hoja de contactos en ~5 min; `mode: full` genera el MP4 y,
  con `make_release`, lo publica como Release.
- **Añadir un vídeo**: copia `shorts/_template` a `shorts/<slug>/`, escribe `script.txt`,
  adapta `story.js` (el `TOTAL` debe ser duración de la voz × 30) y `audio.json`.
  Al hacer push a `main` se renderiza solo.
- **Voz**: en CI se genera con `edge-tts` a partir de `voice_plan.json` (timings exactos).
  Si subes tu propio `voice.mp3` (ElevenLabs, etc.), se usa ese y manda el timing real.
- **Salida**: `out/<slug>.mp4` (1080×1920, 30 fps, H.264 + AAC), `out/qa_sheet.jpg`,
  `out/summary.json`; en Actions quedan como artefactos `video-<slug>` y `stills-<slug>`.
- **Coste**: repo público = minutos gratis. Un short de 20 s con 6 shards ≈ 45 min de runner.

## Quick start (local)

Requirements: Node 22+, Python 3.10+ with `numpy` + `Pillow`, ffmpeg, Playwright + Chromium.

```bash
npm install
npx playwright install chromium
pip install numpy pillow edge-tts

# full render of the demo short (6 parallel shards if you run it in CI)
python pipeline/build.py --short soldier-who-never-left --chunks 6

# fast look check: 3 stills per shot + contact sheet
python pipeline/build.py --short soldier-who-never-left --stills
```

Outputs: `out/<slug>.mp4`, `out/qa_sheet.jpg`, `out/summary.json`.
On Windows, run under Git Bash or WSL if you want `xvfb`-free local rendering; the CI path
is the supported one.

## Render in GitHub Actions

1. Push the repo to GitHub (public repo = free Actions minutes; private = 2,000 min/month).
2. **Actions → Render short → Run workflow**.
   - `short`: leave empty to build every folder under `shorts/`.
   - `chunks`: parallel shards. 6 is a good default for ~20 s; use 8–10 for 45–60 s.
   - `mode`: `stills` for a contact-sheet preview, `full` for the MP4.
   - `make_release`: publish the MP4 as a GitHub Release.
3. Adding or changing a short under `shorts/` on `main` also triggers a full render.

Artifacts per run: `video-<slug>` (MP4 + QA sheet + summary), `stills-<slug>`, `plan`
(timings and voice). Releases are tagged `render-<run>-<attempt>`.

Measured on `ubuntu-24.04`: **2.4 s/frame** per shard (SwiftShader WebGL), so a 592-frame
short with 6 shards takes about 25 minutes wall-clock and ~45 job-minutes. `chunks`
multiplies runner usage: 6 shards × ~12 min ≈ 72 job-minutes per 20 s short.
Keep the repo public if you do not want to pay for that.

The workflows pin `ubuntu-24.04`: Playwright's browser builds do not support the
`ubuntu-latest` (26.04) image yet.

## Add a new short

```bash
cp -r shorts/_template shorts/my-short
```

1. **`script.txt`** — narration only, about 3.7 words/s (20 s ≈ 75 words, 30 s ≈ 110).
   Hook first sentence, escalation, twist in the last line.
2. **`voice_plan.json`** — optional. Each phrase with a `t` start time. The voiceover is
   generated per phrase and fitted into its slot (never stretched), which makes the
   timings exact. Without it, the whole script is synthesized once and aligned with
   silence detection (`pipeline/timing.py`).
3. **`story.js`** — the direction: `SHOTS`, camera keys, lights, `worldAt`, `actorsAt`,
   `fxAt`. Start from `shorts/soldier-who-never-left/story.js`; `TOTAL` must equal
   `round(voice duration × 30)`. The planner refuses to render on a mismatch.
4. **`audio.json`** — music preset (`march`/`soft`/`none`), BPM, chord progression,
   `music_end` (the bed stops on the twist, a drone takes over) and SFX cues
   (`{"t": seconds, "kind": "whoosh", "gain": 0.5}`).
5. Push. The workflow plans, renders and delivers.

To use your own recording instead of TTS, drop `voice.mp3` (plus `script.txt`) in the
short folder: it takes precedence over `voice_plan.json`.

## Pipeline stages

| Stage | File | What it does |
|---|---|---|
| prepare | `pipeline/prepare.mjs` | Copies the engine + `story.js` into `work/<slug>/web`, reads `TOTAL`/`SHOTS` |
| plan | `pipeline/plan.py` | Builds/accepts the voice, aligns words, checks audio vs `TOTAL`, splits shards |
| tts | `pipeline/tts.py` | edge-tts (CI) / Google TTS or SAPI (local preview), per-phrase placement |
| timing | `pipeline/timing.py` | whisper word timestamps or silence+DP alignment with the script |
| frames | `pipeline/render.mjs` | Playwright + SwiftShader WebGL, `renderFrame(f)` → JPEG |
| audio | `pipeline/audio_gen.py` | Music bed and SFX synthesized with numpy from `audio.json` |
| mix | `pipeline/mix.py` | Music pinned at 50 % of the voice (−6 dB), SFX ≤ 50 %, peak guard |
| finish | `pipeline/finish.py` | loudnorm −14 LUFS, H.264 CRF 17, freeze/black QA, contact sheet |

## The rules the pipeline enforces

- **Music at −6.0 dB relative to the voice**, SFX at or below it. `mix.py` measures the
  gated RMS of each stem and fails if the ratio is off by more than 0.5 dB.
- **Audio and picture are the same length.** The voice is padded/trimmed to
  `TOTAL / 30 s`; a longer voice fails with a clear message.
- **No missing frames.** `finish.py` verifies all `TOTAL` frames exist before encoding.
- **CI fails loudly** on a blank page, WebGL errors, missing frames or a broken mix.

## Troubleshooting

- **WebGL is unavailable / blank frames** — the workflow renders headed Chromium under
  `xvfb` with `--use-angle=swiftshader --enable-unsafe-swiftshader`. If it still fails,
  try `HEADLESS=1` (Playwright's headless shell) in the render step env.
- **`voice is 21.4s but story.js TOTAL=592`** — update `TOTAL` and the shot/camera frame
  numbers in `story.js`, or trim the voice.
- **`music is not at -6 dB`** — the music bed is silent or the voice is silent; check
  `work/<slug>/mix_report.json`.
- **TTS blocked** — commit `voice.mp3` in the short folder; the planner uses it directly.

## Credits

Engine, look-development rules and the cast library come from
[`mromidev/claude-animated-shorts`](https://github.com/mromidev/claude-animated-shorts) (MIT):
`toon.ts` → `engine/toonbase.js` + `engine/roman.js`. [three.js](https://threejs.org) r160 (MIT).
Everything else in this repo is MIT — see [LICENSE](LICENSE).
