# New short — 5 files

Copy this folder to `shorts/<slug>/` and fill it in.

| File | Required | Purpose |
|---|---|---|
| `script.txt` | yes | Narration only, no stage directions. ~3.7 words/s. |
| `story.js` | yes | Shot plan and direction (copy `../soldier-who-never-left/story.js` as reference). `TOTAL` = voice seconds × 30. |
| `audio.json` | yes | Music preset + SFX cue list. |
| `voice_plan.json` | optional | Per-phrase start times → exact, deterministic TTS timing. Delete to let `timing.py` align a single take. |
| `short.json` | optional | `{"title": "...", "hook": "..."}` used for the MP4 name and release title. |
| `voice.mp3` | optional | Your own recording. Takes precedence over TTS. |

Keep `TOTAL` in `story.js` equal to the voice duration × 30. The planner pads small
rounding differences and fails loudly on a real mismatch (it will print the numbers).

Then: commit, push to `main`, or run **Actions → Render short** with `mode=stills` first
to check the look before the full render.
