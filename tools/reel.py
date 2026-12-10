"""One command from idea to checked 9:16 reel.

    python tools/reel.py "why does a 7-character link never collide?"   # plan with Claude, then everything below
    python tools/reel.py videos/my-topic/plan.json                       # start from a plan you (or /reel) wrote

Steps, each skipped when its inputs haven't changed since the last run:
  1. plan      idea -> videos/<slug>/plan.json (tools/plan.py, Claude API)
  2. voice     beats -> script.txt -> audio/voice.mp3 + words.json (tools/voiceover.py)
  3. tighten   trim pauses, -14 LUFS -> audio/voice_tight.mp3 + words_tight.json (tools/tighten.py)
  4. clips     skill beats -> animation-skills/skills/<skill>/build.py -> clips/*.mp4
  5. render    beats timed to the words -> Remotion "PlanReel" -> renders/<slug>.mp4
  6. check     contact sheet (one frame per beat, Instagram safe area in red) + timing checks
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from audio_utils import ensure_ffmpeg_on_path, workspace_root
from new_video import slugify
from reel_plan import PlanError, skill_spec, validate_plan

ROOT = workspace_root()
TOOLS = ROOT / "tools"
SKILLS = ROOT / "animation-skills" / "skills"
KIT = ROOT / "animation-skills" / "kit"
FPS, W, H = 30, 1080, 1920
SAFE_TOP, SAFE_BOTTOM, SAFE_SIDE = 220, 1500, 100  # same safe area as animation-skills/kit/anim.py
TAIL_MS = 600  # silence after the last word


def say(msg: str) -> None:
    print(f"\n\033[1m== {msg}\033[0m", flush=True)


def sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def run(cmd: list, **kw) -> None:
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def ffprobe_bin() -> str:
    ffmpeg = Path(ensure_ffmpeg_on_path())
    for name in ("ffprobe.exe", "ffprobe"):
        if (ffmpeg.parent / name).exists():
            return str(ffmpeg.parent / name)
    return "ffprobe"


def media_duration_ms(path: Path) -> int:
    out = subprocess.check_output(
        [ffprobe_bin(), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], text=True
    )
    return round(float(out.strip()) * 1000)


def has_audio(path: Path) -> bool:
    out = subprocess.check_output(
        [ffprobe_bin(), "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        text=True,
    )
    return "audio" in out


class Stamp:
    """Remembers what each step was built from, so a re-run only redoes what changed."""

    def __init__(self, path: Path):
        self.path = path
        self.data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def fresh(self, step: str, key: str, *outputs: Path) -> bool:
        return self.data.get(step) == key and all(p.exists() for p in outputs)

    def mark(self, step: str, key: str) -> None:
        self.data[step] = key
        self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")

    def drop(self, *steps: str) -> None:
        for s in steps:
            self.data.pop(s, None)


# ---------------------------------------------------------------- 1. plan

def load_or_make_plan(target: str, args) -> tuple[dict, Path]:
    p = Path(target)
    if p.suffix == ".json" and p.exists():
        plan = json.loads(p.read_text(encoding="utf-8"))
        validate_plan(plan)
        return plan, p.resolve()
    if p.suffix == ".json":
        sys.exit(f"plan not found: {p}")

    say("1/6 plan: asking Claude for a plan")
    import plan as planner

    _, has_about = planner.read_context(ROOT)
    if not has_about and not args.skip_about_me:
        sys.exit(
            "brand/about_me/ is missing. Run the about-me interview first (see CLAUDE.md),\n"
            "or pass --skip-about-me to plan without it."
        )
    plan = planner.plan_idea(target, args.slug, ROOT)
    validate_plan(plan)
    path = ROOT / "videos" / plan["slug"] / "plan.json"
    if path.exists() and not args.force_plan:
        sys.exit(f"{path} already exists. Re-run with that path to render it, or add --force-plan to replace it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Plan: {path} ({len(plan['beats'])} beats). Edit it and re-run with that path to change anything.")
    return plan, path


# ---------------------------------------------------------------- 2-3. voice + tighten

def make_voice(plan: dict, vdir: Path, args, stamp: Stamp) -> tuple[Path, list[dict]]:
    audio = vdir / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    script = "\n".join(b["say"].strip() for b in plan["beats"]) + "\n"
    (vdir / "script.txt").write_text(script, encoding="utf-8")

    voice_cfg = dict(plan.get("voice") or {})
    provider = args.provider or voice_cfg.get("provider") or "edge"
    voice = args.voice or voice_cfg.get("voice")
    key = sha({"script": script, "provider": provider, "voice": voice})

    if stamp.fresh("voice", key, audio / "voice.mp3", audio / "words.json"):
        say("2/6 voice: unchanged, reusing audio/voice.mp3")
    else:
        say(f"2/6 voice: {provider}" + (f" ({voice})" if voice else ""))
        cmd = [sys.executable, TOOLS / "voiceover.py", "--provider", provider,
               "--script", vdir / "script.txt", "--out", audio / "voice.mp3", "--normalize"]
        if voice:
            cmd += ["--voice", voice]
        run(cmd)
        stamp.drop("tighten")
        stamp.mark("voice", key)

    tkey = sha({"voice": key, "tempo": args.tempo})
    if args.no_tighten:
        say("3/6 tighten: skipped (--no-tighten)")
        return audio / "voice.mp3", json.loads((audio / "words.json").read_text(encoding="utf-8"))
    if stamp.fresh("tighten", tkey, audio / "voice_tight.mp3", audio / "words_tight.json"):
        say("3/6 tighten: unchanged, reusing audio/voice_tight.mp3")
    else:
        say("3/6 tighten: trimming pauses, -14 LUFS")
        run([sys.executable, TOOLS / "tighten.py", audio, "--tempo", args.tempo])
        stamp.mark("tighten", tkey)
    return audio / "voice_tight.mp3", json.loads((audio / "words_tight.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- beat timing

def _norm(token: str) -> str:
    return re.sub(r"[^a-z0-9]", "", token.lower())


def align_beats(plan: dict, words: list[dict], total_ms: int) -> list[tuple[int, int]]:
    """Start/end ms of each beat: find each beat's first words in the spoken word list."""
    spoken = [_norm(w["text"]) for w in words]
    beat_tokens = [[t for t in map(_norm, b["say"].split()) if t] for b in plan["beats"]]
    n_written = sum(len(t) for t in beat_tokens) or 1
    scale = len(spoken) / n_written  # TTS can split or merge tokens ("3.5" -> "3", "5")

    starts: list[int] = [0] * len(beat_tokens)
    cursor = 0
    written_before = 0
    for i in range(1, len(beat_tokens)):
        written_before += len(beat_tokens[i - 1])
        guess = min(len(spoken) - 1, max(cursor + 1, round(written_before * scale)))
        first = beat_tokens[i][:2]
        best = None
        for d in range(0, 8):
            for j in (guess - d, guess + d):
                if cursor < j < len(spoken) and spoken[j] == first[0] and (
                    len(first) < 2 or j + 1 >= len(spoken) or spoken[j + 1] == first[1]
                ):
                    best = j
                    break
            if best is not None:
                break
        if best is None:  # TTS reworded the first words ("62" -> "sixty-two"): look for the sentence break instead
            for d in range(0, 8):
                for j in (guess - d, guess + d):
                    if cursor < j < len(spoken) and words[j - 1]["text"].rstrip().endswith((".", "!", "?")):
                        best = j
                        break
                if best is not None:
                    break
        idx = best if best is not None else guess
        idx = max(idx, cursor + 1) if cursor + 1 < len(spoken) else cursor
        starts[i] = words[idx]["startMs"] if words else round(total_ms * i / len(beat_tokens))
        cursor = idx

    bounds = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else total_ms
        bounds.append((s, max(e, s + 1000 // FPS)))
    return bounds


# ---------------------------------------------------------------- 4. skill clips

def build_clips(plan: dict, vdir: Path, stamp: Stamp) -> dict[int, Path]:
    clips: dict[int, Path] = {}
    skill_beats = [(i, b) for i, b in enumerate(plan["beats"]) if b["visual"]["type"] == "skill"]
    if not skill_beats:
        say("4/6 clips: no skill beats")
        return clips
    cdir = vdir / "clips"
    cdir.mkdir(exist_ok=True)
    for i, beat in skill_beats:
        v = beat["visual"]
        skill = v["skill"]
        build = SKILLS / skill / "build.py"
        if not build.exists():
            sys.exit(f"beat {i + 1}: {build} not found")
        spec = skill_spec(v)
        name = f"beat-{i + 1:02d}.{skill}"
        spec["out"] = f"{name}.mp4"
        spec_path = cdir / f"{name}.json"
        out = cdir / f"{name}.mp4"
        key = sha(spec)
        if stamp.fresh(f"clip:{name}", key, out):
            say(f"4/6 clips: beat {i + 1} /{skill} unchanged")
        else:
            say(f"4/6 clips: beat {i + 1} /{skill}")
            spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")
            run([sys.executable, build, spec_path])
            stamp.mark(f"clip:{name}", key)
        clips[i] = out
    return clips


# ---------------------------------------------------------------- 5. render

def stage(src: Path, rel: str) -> str:
    """Copy a file into public/ so Remotion's staticFile() can load it."""
    dst = ROOT / "public" / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return rel


def render(plan: dict, vdir: Path, audio: Path, words: list[dict], clips: dict[int, Path], args) -> tuple[Path, dict]:
    slug = plan["slug"]
    total_ms = media_duration_ms(audio) + TAIL_MS
    bounds = align_beats(plan, words, total_ms)

    beats = []
    for i, (beat, (s, e)) in enumerate(zip(plan["beats"], bounds)):
        v = dict(beat["visual"])
        if v["type"] == "skill":
            clip = clips[i]
            v = {"type": "clip", "skill": v["skill"], "durationMs": media_duration_ms(clip),
                 "src": stage(clip, f"reels/{slug}/{clip.name}")}
        elif v["type"] == "title":
            v.setdefault("kicker", None)
        beats.append({"startMs": s, "endMs": e, "visual": v})

    props = {"audio": stage(audio, f"reels/{slug}/voice.mp3"), "durationMs": total_ms, "words": words, "beats": beats}
    renders = vdir / "renders"
    renders.mkdir(exist_ok=True)
    props_path = renders / "props.json"
    props_path.write_text(json.dumps(props, indent=2, ensure_ascii=False), encoding="utf-8")
    out = renders / f"{slug}.mp4"

    say(f"5/6 render: Remotion PlanReel, {len(beats)} beats, {total_ms / 1000:.1f}s")
    npx = shutil.which("npx") or "npx"
    cmd = [npx, "remotion", "render", "src/index.ts", "PlanReel", out, f"--props={props_path}"]
    if args.browser:
        cmd.append(f"--browser-executable={args.browser}")
    if args.concurrency:
        cmd.append(f"--concurrency={args.concurrency}")
    run(cmd, cwd=ROOT)
    return out, props


# ---------------------------------------------------------------- 6. check

def contact_sheet(video: Path, props: dict, out: Path) -> None:
    """One frame from the middle of each beat, Instagram's safe area in red."""
    frames = [round((b["startMs"] + b["endMs"]) / 2000 * FPS) for b in props["beats"]]
    cols = min(len(frames), 6)
    rows = math.ceil(len(frames) / cols)
    tw, th = 270, 480
    k = tw / W
    select = "+".join(f"eq(n\\,{f})" for f in frames)
    draw = (f"drawbox=x={SAFE_SIDE * k:.0f}:y={SAFE_TOP * k:.0f}:w={(W - 2 * SAFE_SIDE) * k:.0f}:"
            f"h={(SAFE_BOTTOM - SAFE_TOP) * k:.0f}:color=red@0.8:t=2")
    vf = f"select='{select}',scale={tw}:{th},{draw},tile={cols}x{rows}:padding=6:color=white"
    run([ensure_ffmpeg_on_path(), "-v", "error", "-y", "-i", video, "-vf", vf, "-fps_mode", "vfr",
         "-frames:v", "1", out])


def check(plan: dict, video: Path, props: dict, vdir: Path) -> bool:
    say("6/6 check")
    sheet = vdir / "renders" / f"{plan['slug']}.sheet.jpg"
    contact_sheet(video, props, sheet)
    design = json.loads((ROOT / "brand" / "design.json").read_text(encoding="utf-8"))
    max_hold = float(design.get("max_hold", 3.0))

    problems, notes = [], []
    got = media_duration_ms(video)
    if abs(got - props["durationMs"]) > 250:
        problems.append(f"video is {got / 1000:.2f}s, expected {props['durationMs'] / 1000:.2f}s")
    if not has_audio(video):
        problems.append("video has no audio track")
    if not props["words"]:
        problems.append("no caption words")
    for i, b in enumerate(props["beats"], 1):
        d = (b["endMs"] - b["startMs"]) / 1000
        if d < 0.8:
            problems.append(f"beat {i} lasts only {d:.2f}s: its words were probably not found in the voiceover")
        elif d > 2 * max_hold:
            notes.append(f"beat {i} holds one visual for {d:.1f}s (brand max_hold {max_hold:g}s): consider splitting it")
    wpm = len(props["words"]) / (props["durationMs"] / 60000)

    report = {"video": str(video), "sheet": str(sheet), "duration_s": round(got / 1000, 2), "wpm": round(wpm),
              "beats": [{"n": i + 1, "start_s": round(b["startMs"] / 1000, 2), "end_s": round(b["endMs"] / 1000, 2),
                         "visual": b["visual"]["type"]} for i, b in enumerate(props["beats"])],
              "problems": problems, "notes": notes}
    (vdir / "renders" / "check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    for b in report["beats"]:
        print(f"  beat {b['n']:>2}  {b['start_s']:6.2f}-{b['end_s']:6.2f}s  {b['visual']}")
    print(f"  {report['duration_s']}s, {report['wpm']} WPM")
    for n in notes:
        print(f"  note: {n}")
    for p in problems:
        print(f"  PROBLEM: {p}")
    print(f"\nVideo: {video}\nSheet: {sheet}  (look at it: text inside the red frame, nothing cut off)")
    return not problems


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description="Idea or plan.json -> voiced, captioned, checked 9:16 reel.",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("target", help='an idea in quotes, or a path to videos/<slug>/plan.json')
    ap.add_argument("--slug", help="folder name when planning from an idea")
    ap.add_argument("--provider", choices=["edge", "elevenlabs"], help="voice provider (default: plan's, else edge)")
    ap.add_argument("--voice", help="voice name or id for the provider")
    ap.add_argument("--tempo", type=float, default=1.06, help="tighten.py tempo (default 1.06)")
    ap.add_argument("--no-tighten", action="store_true", help="use the raw voiceover")
    ap.add_argument("--redo", action="store_true", help="ignore cached steps and rebuild everything")
    ap.add_argument("--plan-only", action="store_true", help="stop after writing plan.json")
    ap.add_argument("--force-plan", action="store_true", help="replace an existing plan.json when planning from an idea")
    ap.add_argument("--skip-about-me", action="store_true", help="plan without brand/about_me/")
    ap.add_argument("--browser", help="Chrome/Chromium for Remotion (--browser-executable)")
    ap.add_argument("--concurrency", help="Remotion render concurrency")
    args = ap.parse_args()

    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
    except ImportError:
        pass

    try:
        plan, plan_path = load_or_make_plan(args.target, args)
    except PlanError as e:
        sys.exit(f"plan.json: {e}")
    plan["slug"] = slugify(plan["slug"])
    if args.plan_only:
        return 0

    vdir = plan_path.parent
    stamp = Stamp(vdir / ".reel-cache.json")
    if args.redo:
        stamp.data = {}

    try:
        audio, words = make_voice(plan, vdir, args, stamp)
        clips = build_clips(plan, vdir, stamp)
        video, props = render(plan, vdir, audio, words, clips, args)
    except subprocess.CalledProcessError as e:
        step = Path(str(e.cmd[1])).name if len(e.cmd) > 1 else str(e.cmd[0])
        sys.exit(f"\nstopped: {step} failed (exit {e.returncode}). Fix the error above and run the same command again;"
                 " finished steps are reused.")
    return 0 if check(plan, video, props, vdir) else 1


if __name__ == "__main__":
    sys.exit(main())
