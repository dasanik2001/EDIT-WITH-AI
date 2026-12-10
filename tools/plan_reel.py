"""Turn a one-line idea into a reel plan: script, beats, a style pick and per-scene specs.

The specs are the JSON files the quick animation skills render (animation-skills/skills/<skill>/build.py),
so every scene can be built with one command. Each spec is checked with that skill's own `check()`
before it is written; if one fails, the errors go back to Claude for a fix.

    python tools/plan_reel.py "why do cats always land on their feet"
    python tools/plan_reel.py "0 to 10K subscribers in 6 months: 120, 400, 1.1K, 2.5K, 6K, 10K" --style graph
    python tools/plan_reel.py "..." --render            # also renders every scene to mp4
    python tools/plan_reel.py --from-plan videos/<slug>/plan.json   # re-check and rewrite files after hand edits

Writes videos/<slug>/: plan.json, script.txt (ready for voiceover.py), beats.md and scenes/NN-<name>.<skill>.json.
Needs ANTHROPIC_API_KEY in .env (or `ant auth login`).
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from audio_utils import workspace_root

ROOT = workspace_root()
SKILLS_DIR = ROOT / "animation-skills" / "skills"
MODEL = "claude-opus-5-5"
MAX_REPAIRS = 2

# The quick skills that render from a JSON spec, with what the picture is. The templates change words,
# not shapes, so the motif must fit the beat.
SKILLS: dict[str, str] = {
    "minimalistic-graphics": "Black-and-white hairline steps; one white dot hops up them, an orbit draws at the top. "
    "1-2 quiet lowercase lines (line two lands at the top). Fits steady progress, habits, patience. ~3.8 s.",
    "dan-koe": "Black-and-white: one dot grows into a hairline tree that splits in two at every level, the tips light up. "
    "1-2 quiet lowercase lines. Fits one thing becoming many: choices, compounding, consequences. ~4 s.",
    "graph": "Minimal line graph that draws itself while one big number counts up to the final value. "
    "Black on white or white on black. ONLY with real numbers from the idea; never invent data. 4 s.",
    "map-route": "3D white city map: a route draws from start to a destination pin, ETA counts down, destination card. "
    "Fits journeys, commutes, 'from A to B'. Needs destination, minutes, distance. 4 s.",
    "breakdown": "3D phone on a dark backdrop explodes into 6 layers, each labelled with a name and a short note. "
    "Fits 'what's inside', teardowns, 'six parts of X' lists. 4.2 s.",
    "kurzgesagt": "Flat-vector space: planets stacked to scale between Earth and the Moon, 1-3 white captions, "
    "a bright pill tag at the payoff. The picture is fixed to that space scene; fits space/scale/science hooks. 4 s.",
    "low-poly": "PS1-style low-poly: a dog waits on a train platform, a train passes, he is still there (snow optional). "
    "1-2 small yellow captions plus a station sign. Fits loyalty, waiting, time passing, sad true stories. 4.8 s.",
    "minecraft": "Blocky voxel cottage builds itself block by block; line one drops in, a big line two slams in. "
    "Fits building something step by step. Line one <=17 chars, line two <=9. 4 s.",
}

# Which skills look like they belong in the same reel.
FAMILIES = [
    ["minimalistic-graphics", "dan-koe", "graph"],  # black-and-white line art
    ["map-route", "breakdown"],  # clean 3D product/explainer
    ["kurzgesagt"],
    ["low-poly"],
    ["minecraft"],
]


# ---------------------------------------------------------------- output schema


def _str_list() -> dict:
    return {"type": "array", "items": {"type": "string"}}


def _spec_schema(skill: str, props: dict) -> dict:
    props = {"skill": {"type": "string", "const": skill}, **props}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


HOLD = {"type": "number", "description": "Extra seconds to hold the last frame so the clip covers its beat (0 for none)."}

SPEC_SCHEMAS = [
    _spec_schema("minimalistic-graphics", {"lines": _str_list(), "steps": {"type": "integer"}, "light": {"type": "boolean"}, "hold": HOLD}),
    _spec_schema("dan-koe", {"lines": _str_list(), "depth": {"type": "integer"}, "seed": {"type": "integer"}, "light": {"type": "boolean"}, "hold": HOLD}),
    _spec_schema("graph", {
        "label": {"type": "string"}, "values": {"type": "array", "items": {"type": "number"}}, "labels": _str_list(),
        "final": {"anyOf": [{"type": "number"}, {"type": "null"}]}, "prefix": {"type": "string"}, "suffix": {"type": "string"},
        "decimals": {"type": "integer"}, "dark": {"type": "boolean"}, "hold": HOLD}),
    _spec_schema("map-route", {
        "destination": {"type": "string"}, "minutes": {"type": "number"}, "distance": {"type": "number"},
        "unit": {"type": "string", "enum": ["km", "mi"]}, "places": _str_list(), "accent": {"type": "string"},
        "seed": {"type": "integer"}, "hold": HOLD}),
    _spec_schema("breakdown", {
        "title": {"type": "string"}, "subtitle": {"type": "string"},
        "labels": {"type": "array", "items": _str_list()}, "time": {"type": "string"}, "date": {"type": "string"},
        "accent": {"type": "string"}, "hold": HOLD}),
    _spec_schema("kurzgesagt", {"lines": _str_list(), "tag": {"type": "string"}, "hold": HOLD}),
    _spec_schema("low-poly", {
        "lines": _str_list(), "sign": {"type": "string"}, "prev": {"type": "string"}, "next": {"type": "string"},
        "snow": {"type": "boolean"}, "hold": HOLD}),
    _spec_schema("minecraft", {"lines": _str_list(), "hold": HOLD}),
]

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Working title, under 60 characters."},
        "slug": {"type": "string", "description": "lowercase-kebab-case folder name, 2-5 words."},
        "hook": {"type": "string", "description": "The first spoken line; must stop the scroll in under 2 seconds."},
        "script": {**_str_list(), "description": "The full voiceover, one spoken sentence per item, hook first."},
        "beats": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "beat": {"type": "integer"},
                    "name": {"type": "string", "description": "Short role, e.g. Hook, Setup, Twist, Payoff, CTA."},
                    "spoken": {"type": "string", "description": "The script sentence(s) this beat covers, verbatim."},
                    "visual": {"type": "string", "description": "What is on screen, in one line."},
                    "seconds": {"type": "number", "description": "Estimated spoken length at ~2.6 words per second."},
                },
                "required": ["beat", "name", "spoken", "visual", "seconds"],
                "additionalProperties": False,
            },
        },
        "style": {
            "type": "object",
            "properties": {
                "skill": {"type": "string", "enum": list(SKILLS)},
                "reason": {"type": "string", "description": "One sentence on why this look fits the idea."},
            },
            "required": ["skill", "reason"],
            "additionalProperties": False,
        },
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "beat": {"type": "integer"},
                    "name": {"type": "string", "description": "lowercase-kebab-case, e.g. hook, the-twist."},
                    "spec": {"anyOf": SPEC_SCHEMAS},
                },
                "required": ["beat", "name", "spec"],
                "additionalProperties": False,
            },
        },
        "checks": {**_str_list(), "description": "Facts, numbers or names the creator must verify before publishing."},
    },
    "required": ["title", "slug", "hook", "script", "beats", "style", "scenes", "checks"],
    "additionalProperties": False,
}


# ---------------------------------------------------------------- prompt


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def brand_context(skip_about_me: bool) -> str:
    brand = ROOT / "brand"
    parts = [
        "<design_md>\n" + read_text(brand / "design.md") + "\n</design_md>",
        "<design_json>\n" + read_text(brand / "design.json") + "\n</design_json>",
    ]
    about = brand / "about_me"
    if about.is_dir():
        for name in ("who_i_am.md", "how_you_work.md", "voice.md", "competitors.md"):
            text = read_text(about / name)
            if text:
                parts.append(f'<about_me file="{name}">\n{text}\n</about_me>')
    elif not skip_about_me:
        sys.exit(
            "brand/about_me/ is missing. This workspace writes scripts in the creator's own voice, so run the\n"
            "about-me interview first (setup.ps1, or ask Claude Code to run the about-me setup), or pass\n"
            "--skip-about-me to plan with a neutral voice."
        )
    return "\n\n".join(parts)


def system_prompt(skip_about_me: bool) -> str:
    skills = "\n".join(f"- {name}: {desc}" for name, desc in SKILLS.items())
    families = "\n".join("- " + ", ".join(f) for f in FAMILIES)
    return f"""You plan 9:16 short-form reels (Instagram Reels, YouTube Shorts, TikTok) for one creator.
Given a one-line idea, write the voiceover script, split it into beats, pick a visual style and write one
render spec per beat for the animation skills below.

<script_rules>
- 20 to 40 seconds spoken (about 50 to 100 words). Plain spoken English, short sentences, no filler intros.
- Beat 1 is the hook: a question, a surprising claim or a stake, spoken in under 2 seconds.
- Every beat earns the next. End on a payoff, then at most one short CTA line.
- Write in the creator's voice from about_me when it is given. Follow the brand rules, especially "Never".
- Never invent statistics, dates or quotes. If the idea needs a number you are not sure of, phrase around it
  and list it under "checks". Put every fact a viewer could dispute under "checks" too.
</script_rules>

<visual_skills>
Each scene is one short clip rendered from a JSON spec. The template sets the picture; the spec only sets
the words and a few options, so pick a skill whose fixed picture fits the beat.
{skills}
</visual_skills>

<style_rules>
- Pick one primary style for the reel and use it for most scenes. Mix only within one family, so the reel
  looks like one piece:
{families}
- One scene per beat, in beat order, same beat numbers.
- On-screen text is a short caption of the beat, not the whole sentence. Respect each skill's limits:
  lines 1-2 items (kurzgesagt 1-3), each under ~28 characters; minecraft line one <=17, line two <=9;
  minimalistic-graphics steps 3-7; dan-koe depth 6-10; breakdown exactly 6 labels, each ["Name <=16", "note <=22"]
  or ["", ""]; low-poly sign/prev/next use only letters, digits, spaces, dots and dashes (sign <=20, prev/next <=9);
  graph needs 2+ values all >= 0 and only real numbers from the idea; map-route accent and breakdown accent
  are hex like "#6D28D9" (use the brand accent).
- Line-art skills (minimalistic-graphics, dan-koe): lowercase, no emojis, no exclamation marks.
- Set "hold" so clip length plus hold roughly covers the beat's seconds (clip lengths are given above).
</style_rules>

<brand>
{brand_context(skip_about_me)}
</brand>"""


# ---------------------------------------------------------------- validation against build.py


def load_builder(skill: str):
    path = SKILLS_DIR / skill / "build.py"
    spec = importlib.util.spec_from_file_location(f"build_{skill.replace('-', '_')}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # build.py only defines DEFAULTS and check() at import time
    return module


def to_file_spec(spec: dict) -> dict:
    """the spec as build.py reads it: no 'skill' key, no zero hold"""
    out = {k: v for k, v in spec.items() if k != "skill"}
    if not out.get("hold"):
        out.pop("hold", None)
    return out


def check_scene(skill: str, spec: dict) -> tuple[list[str], list[str]]:
    """runs the skill's own check(); returns (errors, notes)"""
    if skill not in SKILLS:
        return [f"unknown skill {skill!r}"], []
    builder = load_builder(skill)
    merged = copy.deepcopy(spec)
    for k, v in builder.DEFAULTS.items():
        merged.setdefault(k, copy.deepcopy(v))
    errors: list[str] = []
    unknown = sorted(set(merged) - set(builder.DEFAULTS) - {"out", "hold", "template"})
    if unknown:
        errors.append(f"unknown fields {unknown}")
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            builder.check(merged)
    except SystemExit as e:
        errors.append(str(e.code))
    except Exception as e:  # a malformed field can make check() itself raise
        errors.append(f"{type(e).__name__}: {e}")
    notes = [line.removeprefix("note: ") for line in buf.getvalue().splitlines() if line.strip()]
    return errors, notes


def validate(plan: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    notes: list[str] = []
    beats = [b["beat"] for b in plan["beats"]]
    scenes = [s["beat"] for s in plan["scenes"]]
    if not plan["beats"]:
        errors.append("plan has no beats")
    if scenes != beats:
        errors.append(f"scenes must be one per beat in the same order: beats {beats}, scenes {scenes}")
    for scene in plan["scenes"]:
        skill = scene["spec"].get("skill", "")
        errs, nts = check_scene(skill, to_file_spec(scene["spec"]))
        where = f"scene {scene['beat']} ({skill})"
        errors += [f"{where}: {e}" for e in errs]
        notes += [f"{where}: {n}" for n in nts]
    return errors, notes


# ---------------------------------------------------------------- Claude


def plan_with_claude(idea: str, style: str | None, skip_about_me: bool, effort: str) -> dict:
    import anthropic
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    if os.environ.get("ANTHROPIC_API_KEY", "").startswith("your_"):
        del os.environ["ANTHROPIC_API_KEY"]  # the .env.example placeholder; fall back to `ant auth login`
    client = anthropic.Anthropic()

    ask = f"Idea: {idea}"
    if style:
        ask += f"\nUse {style} as the primary style."
    messages: list[dict] = [{"role": "user", "content": ask}]
    system = system_prompt(skip_about_me)

    for attempt in range(MAX_REPAIRS + 1):
        print("asking Claude for a plan ..." if attempt == 0 else f"asking Claude to fix the specs (try {attempt}) ...", flush=True)
        try:
            with client.beta.messages.stream(
                model=MODEL,
                max_tokens=32000,
                system=system,
                messages=messages,
                thinking={"type": "adaptive"},
                output_config={"effort": effort, "format": {"type": "json_schema", "schema": PLAN_SCHEMA}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                response = stream.get_final_message()
        except anthropic.AuthenticationError:
            sys.exit("Claude API: not signed in. Run `ant auth login`, or set ANTHROPIC_API_KEY in .env.")
        except anthropic.RateLimitError:
            sys.exit("Claude API: still rate limited after retries. Try again in a minute.")
        except anthropic.APIStatusError as e:
            sys.exit(f"Claude API error {e.status_code}: {e.message}")
        except anthropic.APIConnectionError:
            sys.exit("Claude API: network error. Check your connection.")

        if response.stop_reason == "refusal":
            sys.exit("Claude declined to plan this idea. Try rephrasing it.")
        if response.stop_reason == "max_tokens":
            sys.exit("The plan was cut off (max_tokens). Try a narrower idea.")
        text = next(b.text for b in response.content if b.type == "text")
        plan = json.loads(text)

        errors, _ = validate(plan)
        if not errors:
            return plan
        print("  spec problems:\n  - " + "\n  - ".join(errors), flush=True)
        messages += [
            {"role": "assistant", "content": response.content},
            {"role": "user", "content": "These specs fail the renderer's checks. Return the whole plan again with them fixed:\n- "
             + "\n- ".join(errors)},
        ]
    print("warning: some specs still fail the checks; writing the plan anyway so you can fix them by hand.")
    return plan


# ---------------------------------------------------------------- output


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:60] or "reel"


def beats_md(plan: dict) -> str:
    style = plan["style"]
    rows = [
        f"# {plan['title']}",
        "",
        "Format: `1080x1920` (9:16), `30 fps`",
        f"Style: `/{style['skill']}` ({style['reason']})",
        "",
        "| Beat | Scene Visual | Spoken | Spec |",
        "|---|---|---|---|",
    ]
    specs = {s["beat"]: s for s in plan["scenes"]}
    for b in plan["beats"]:
        s = specs.get(b["beat"])
        spec = f"`scenes/{scene_file(s)}`" if s else ""
        rows.append(f"| {b['beat']}. {b['name']} ({b['seconds']:.1f} s) | {b['visual']} | {b['spoken']} | {spec} |")
    if plan["checks"]:
        rows += ["", "## Check before publishing", *[f"- [ ] {c}" for c in plan["checks"]]]
    return "\n".join(rows) + "\n"


def scene_file(scene: dict) -> str:
    return f"{scene['beat']:02d}-{slugify(scene['name'])}.{scene['spec']['skill']}.json"


def write_plan(plan: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "script.txt").write_text("\n".join(plan["script"]) + "\n", encoding="utf-8")
    (out_dir / "beats.md").write_text(beats_md(plan), encoding="utf-8")
    scenes_dir = out_dir / "scenes"
    scenes_dir.mkdir(exist_ok=True)
    for old in scenes_dir.glob("*.json"):
        old.unlink()  # a re-plan replaces the old specs
    paths = []
    for scene in plan["scenes"]:
        path = scenes_dir / scene_file(scene)
        path.write_text(json.dumps(to_file_spec(scene["spec"]), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        paths.append(path)
    for sub in ("audio", "assets", "renders"):
        (out_dir / sub).mkdir(exist_ok=True)
    return paths


def render(paths: list[Path]) -> None:
    for path in paths:
        skill = path.name.split(".")[-2]
        print(f"\n== {path.name}", flush=True)
        subprocess.run([sys.executable, str(SKILLS_DIR / skill / "build.py"), str(path)], check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan a reel from a one-line idea: script, beats, style and scene specs.")
    parser.add_argument("idea", nargs="?", help="The idea, in one line.")
    parser.add_argument("--style", choices=list(SKILLS), help="Force the primary style.")
    parser.add_argument("--out", help="Output folder (default: videos/<slug>).")
    parser.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    parser.add_argument("--skip-about-me", action="store_true", help="Plan without brand/about_me/ (neutral voice).")
    parser.add_argument("--from-plan", metavar="PLAN_JSON", help="Re-check an edited plan.json and rewrite its files; no API call.")
    parser.add_argument("--render", action="store_true", help="Render every scene with its skill's build.py afterwards.")
    args = parser.parse_args()

    if args.from_plan:
        plan_path = Path(args.from_plan).resolve()
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        out_dir = Path(args.out).resolve() if args.out else plan_path.parent
    elif args.idea:
        plan = plan_with_claude(args.idea, args.style, args.skip_about_me, args.effort)
        out_dir = Path(args.out).resolve() if args.out else ROOT / "videos" / slugify(plan["slug"] or plan["title"])
    else:
        parser.error("give an idea, or --from-plan")

    errors, notes = validate(plan)
    paths = write_plan(plan, out_dir)
    total = sum(b["seconds"] for b in plan["beats"])
    print(f"\n{plan['title']}  ({len(plan['beats'])} beats, ~{total:.0f} s, style /{plan['style']['skill']})")
    print(f"wrote {out_dir}")
    for p in paths:
        print(f"  scenes/{p.name}")
    for n in notes:
        print(f"note: {n}")
    for e in errors:
        print(f"ERROR: {e}")
    if plan["checks"]:
        print("check before publishing:\n  - " + "\n  - ".join(plan["checks"]))
    if args.render and not errors:
        render(paths)
    elif not args.render:
        print(f"\nnext: python tools/voiceover.py --provider edge --script {out_dir.relative_to(ROOT) if out_dir.is_relative_to(ROOT) else out_dir}/script.txt ...")
        print("      python tools/plan_reel.py --from-plan <plan.json> --render   (renders every scene)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
