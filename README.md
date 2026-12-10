# EDIT-WITH-AI — Code-First Video & 3D Motion Studio

Create scripted YouTube videos and 9:16 Reels with AI voiceovers (**ElevenLabs** or free **`edge-tts`**), word-level caption sync, **Remotion** motion graphics, and **Three.js 3D animations** (`claude-animation-skills`).

## Features
- **Voice & Captions (`tools/`):**
  - `voiceover.py`: Generate MP3 narration + word-level `words.json` + `captions.srt` via ElevenLabs (`/with-timestamps`) or unlimited free `edge-tts`.
  - `tighten.py`: Trim overly long pauses while remapping exact word timestamps and normalizing to `-14 LUFS` via FFmpeg.
  - `transcribe.py`: Local `openai-whisper` word-level timestamp extractor for custom voice recordings.
  - `captions_to_js.py`: Formats `words_tight.json` into 1–3 word captions for the 3D engine.
- **2D / Kinetic Brand Engine (`src/`):** Remotion v4 compositions wired to `brand/design.json` tokens and local `@fontsource` typography (`Bricolage Grotesque`, `DM Sans`, `Fira Code`).
- **3D Cartoon / Technical Explainer Engine (`animation-skills/`):** Integrated `claude-animation-skills` (`/zach-d-films`, `/stick-figure`, `/map-route`, `/breakdown`, `/graph`, etc.) with Three.js WebGL, ACES Filmic lighting, Bokeh DoF, UnrealBloom, and Playwright rendering.

## Setup on a New Windows PC

```powershell
git clone https://github.com/Ayan-Flash/EDIT-WITH-AI.git
cd EDIT-WITH-AI
.\setup.ps1
```

During setup, `setup.ps1`:
1. Installs FFmpeg, Python TTS/Whisper libraries, Remotion dependencies, and Three.js/Playwright kit packages.
2. Creates a local `.env` from `.env.example` (gitignored) and optionally saves your `ELEVENLABS_API_KEY`.
3. Prompts once for your local **`brand/about_me/`** creator context (`who_i_am.md`, `how_you_work.md`, `voice.md`, `competitors.md`), kept gitignored so personal details never leak to Git.

## Idea to Reel in One Command

```powershell
# Inside Claude Code: Claude writes the plan, then runs the pipeline
/reel why does a 7-character link never collide?

# Or from a terminal: plan with the Claude API (ant auth login, or ANTHROPIC_API_KEY in .env), then build
python tools/reel.py "why does a 7-character link never collide?"

# Re-run after editing videos/<slug>/plan.json (only the changed steps run again)
python tools/reel.py videos/<slug>/plan.json
```

`tools/reel.py` chains: plan (`tools/plan.py`) → `voiceover.py` → `tighten.py` → animation-skill clips (`animation-skills/skills/<skill>/build.py`) → Remotion `PlanReel` composition → contact sheet with the Instagram safe area + timing checks. Output: `videos/<slug>/renders/<slug>.mp4`, `<slug>.sheet.jpg` and `check.json`. The plan format is documented in `tools/reel_plan.py` and `.claude/skills/reel/SKILL.md`.

## Quick Commands

```powershell
# Scaffold a new video folder
python tools/new_video.py my-topic

# Generate AI voiceover (free edge-tts or ElevenLabs)
python tools/voiceover.py --provider edge --script videos/my-topic/script.txt --out videos/my-topic/audio/voice.mp3 --normalize
python tools/voiceover.py --provider elevenlabs --voice Chris --script videos/my-topic/script.txt --out videos/my-topic/audio/voice.mp3 --normalize

# Tighten pauses & normalize loudness
python tools/tighten.py videos/my-topic/audio

# Typecheck & preview Remotion Studio
npm run check
npm run studio

# Render 3D scene stills or MP4
node videos/flight-card-payments/engine/render.mjs stills 1.5,19.2 videos/flight-card-payments/stills
node videos/flight-card-payments/engine/render.mjs video out.mp4 30
```
