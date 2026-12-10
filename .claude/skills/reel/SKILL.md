---
name: reel
description: Turns a one-line idea into a finished, checked 9:16 reel in this studio. Claude writes videos/<slug>/plan.json (narration split into beats, one visual per beat), then tools/reel.py runs voiceover, pause tightening, animation-skill clips, the Remotion render and a contact-sheet check. Use when the user runs /reel or asks to make a reel, short or video from an idea.
---

# /reel

```
idea ──► plan.json ──► voiceover.py ──► tighten.py ──► skill clips ──► Remotion PlanReel ──► contact sheet + checks
         (you)         (edge / ElevenLabs)  (-14 LUFS)    (build.py)      renders/<slug>.mp4      renders/<slug>.sheet.jpg
```

## Before you plan
1. **About me.** If `brand/about_me/` is missing, stop and run the about-me interview first (CLAUDE.md). Then read every file in it; `voice.md` decides how the narration sounds.
2. **Brand.** Read `brand/design.md` and `brand/design.json`. Pace rule: a new visual every 1.5 to 3 s; never fake numbers.

## Steps
1. **Slug.** Pick a short kebab-case slug. If `videos/<slug>/` exists, ask before replacing its plan.
2. **Plan.** Write `videos/<slug>/plan.json` (format below). 25 to 45 s of narration (about 150 words a minute), hook in beat 1, one idea per beat, 1 to 2 short sentences per beat.
3. **Run.** `python tools/reel.py videos/<slug>/plan.json` (Windows: same command in PowerShell). Add `--provider elevenlabs --voice <name>` for ElevenLabs; the default is free edge-tts.
4. **Look** at `videos/<slug>/renders/<slug>.sheet.jpg` (one frame per beat, red frame = Instagram safe area). Read the `PROBLEM:` and `note:` lines the script prints (also in `renders/check.json`).
5. **Fix and re-run** the same command. Only changed steps run again: edit a visual and only the render repeats; edit a `say` and the voice is regenerated.
6. **Hand over** the mp4 path and the sheet.

## plan.json
```json
{
  "slug": "short-links",
  "title": "How short links never collide",
  "voice": {"provider": "edge", "voice": null},
  "beats": [
    {"say": "How does a seven-character link handle billions of clicks?",
     "visual": {"type": "title", "kicker": "System design", "lines": ["Billions", "of clicks"], "highlight": "Billions"}},
    {"say": "Each new link takes the next number from a counter and encodes it in base 62.",
     "visual": {"type": "code", "title": "shorten.py", "lines": [
       {"text": "n = counter.next()", "kind": "normal"},
       {"text": "code = base62(n)", "kind": "add"}]}},
    {"say": "Followers grew every single month.",
     "visual": {"type": "skill", "skill": "graph", "spec": {"label": "Followers", "values": [1, 2, 4, 7, 12]}}}
  ]
}
```
Visuals:
- **`title`**: `lines` (1 to 3 short lines), `highlight` (a word that appears in the lines, shown in Hyper Violet), optional `kicker`.
- **`code`**: `title` (file or command) and up to 8 `lines`, each `{"text", "kind": "normal" | "accent" | "add"}`.
- **`bars`**: `heading` and 2 to 4 `items`, each `{"label", "value", "unit"?, "series": "primary" | "secondary"}`. Real numbers only.
- **`skill`**: `skill` is one of `graph`, `minimalistic-graphics`, `dan-koe`, `map-route`, `breakdown`, `kurzgesagt`, `low-poly`, `minecraft`, and `spec` is that skill's spec (read `animation-skills/skills/<skill>/SKILL.md` for it). The clip renders with the skill's `build.py` and holds its last frame if the beat runs longer. Use 0 to 2 per reel. `/zach-d-films` and `/stick-figure` make whole reels with their own voice, so they are not beat visuals: run those skills directly.

## Timing
The script joins every `say` into `script.txt`, so the voiceover is exactly the plan's text. Each beat starts on its first spoken word in `audio/words_tight.json`; captions are the word-highlight style from the brand (a dark pill over skill clips).

## Without Claude Code
`python tools/reel.py "your idea"` plans with the Claude API first (`tools/plan.py`, needs `ant auth login` or `ANTHROPIC_API_KEY`), then runs everything above. `--plan-only` stops after writing the plan so it can be edited.

## Setup it needs
ffmpeg, Node with `pnpm install` done, `pip install edge-tts python-dotenv` (plus `elevenlabs` / `anthropic` if used). Skill beats need `bash animation-skills/kit/setup.sh` once. If Remotion can't download its browser, pass `--browser <path to Chrome>`.
