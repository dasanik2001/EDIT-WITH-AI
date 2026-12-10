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

# Render a reel from scene JSON (no new TSX per video) — see docs below
python tools/build_props.py videos/url-shortener-reel/scenes.json --render

# Render 3D scene stills or MP4
node videos/flight-card-payments/engine/render.mjs stills 1.5,19.2 videos/flight-card-payments/stills
node videos/flight-card-payments/engine/render.mjs video out.mp4 30
```


## Data-driven reels (`DataReel`)

A reel is one `videos/<slug>/scenes.json` file; the `DataReel` composition renders it with the brand components, sized and timed from the JSON (`calculateMetadata`). Types live in `src/scenes/schema.ts`; `videos/url-shortener-reel/scenes.json` rebuilds the hand-written URL shortener reel this way, and `src/scenes/examples/brand-starter-16x9.json` is a silent 16:9 example.

```jsonc
{
  "format": "9x16",                       // 9x16 | 16x9 | 1x1
  "audio": "audio/my-topic.mp3",          // inside public/, optional
  "captions": { "file": "audio/words_tight.json", "variant": "highlight" },
  "progress": { "stages": ["Write", "Read", "Redirect"] },   // optional top bar
  "transition": "slide-left",             // none | fade | slide-left | slide-up | wipe
  "scenes": [
    { "type": "title", "durationSec": 2.5, "lines": ["7 chars.", "Billions of clicks."], "highlight": "Billions" },
    { "type": "flow", "atWords": "A user pastes", "stage": 0, "nodes": [{ "title": "User" }, { "title": "Load Balancer" }] }
  ]
}
```

- **Scene types:** `title` (BigWordScreen), `code` (CodeWindow), `bars` (MetricBars), `flow` (nodes + packet connectors), `compare` (A vs B with a winner), `stat` (count-up number), `list` (step-by-step items).
- **Timing:** each scene takes `durationSec`, or an anchor: `startMs`, or `atWords` — a phrase from the voiceover, matched in the caption words, so scenes cut on the spoken word. Anchored scenes run to the next scene's start; the reel ends 0.75 s after the last word unless `endMs` is set. Transitions are centred on each cut so anchors stay in sync.
- **Render:** `python tools/build_props.py <scenes.json>` inlines the caption words, checks the audio exists, writes `renders/props.json` (`{"spec": ...}`) and prints the `remotion render ... DataReel` command; add `--render` to run it. In Studio, `DataReel` previews the URL shortener spec.
