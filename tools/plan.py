"""Turn a one-line idea into videos/<slug>/plan.json with Claude (the "plan" step of tools/reel.py).

    python tools/plan.py "why does a 7-character link never collide?"

Credentials: `ant auth login` (or set ANTHROPIC_API_KEY in .env).
Inside Claude Code you don't need this script: the /reel skill has Claude write plan.json itself.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from audio_utils import workspace_root
from new_video import slugify
from reel_plan import ANIMATION_SKILLS, PLAN_SCHEMA, validate_plan

MODEL = "claude-opus-5-5"


def read_context(root: Path) -> tuple[str, bool]:
    """Brand + creator context the plan must follow (CLAUDE.md: read these before scripts)."""
    parts: list[str] = []
    about = root / "brand" / "about_me"
    has_about = about.is_dir() and any(about.glob("*.md"))
    if has_about:
        for f in sorted(about.glob("*.md")):
            parts.append(f"<file path=\"brand/about_me/{f.name}\">\n{f.read_text(encoding='utf-8')}\n</file>")
    for name in ("design.md", "design.json"):
        f = root / "brand" / name
        if f.exists():
            parts.append(f"<file path=\"brand/{name}\">\n{f.read_text(encoding='utf-8')}\n</file>")
    return "\n\n".join(parts), has_about


SYSTEM = """You plan short vertical reels (1080x1920, 30 fps) for a code-first video studio.
Write the narration and pick one visual per beat. The renderer is Remotion with these visuals:
- title: big headline, 1-3 short lines, one highlight word that appears verbatim in the lines, optional small kicker.
- code: a code or terminal card, a title (file name or command) and up to 8 short lines; kind "accent" or "add" marks key lines.
- bars: a comparison bar chart, a heading and 2-4 items with real numbers.
- skill: a short animation from one of these skills, given as spec_json (a JSON string of the skill's spec):
{skills}

Rules:
- 25-45 seconds of narration total, about 150 words a minute. Open with a hook in the first beat.
- One beat per idea: 1-2 short sentences, about 3-6 seconds spoken. A new visual every beat.
- Write the narration the way it should be spoken, in the creator's voice from about_me/voice.md if given.
- Never invent numbers, metrics or quotes. If a fact needs a number you are not sure of, say it without the number.
- Use skill beats sparingly (0-2 per reel) and only when the skill clearly fits the idea.
- Follow the brand files exactly: colours, tone, pace and the Never list."""


def plan_idea(idea: str, slug: str | None, root: Path) -> dict:
    import anthropic

    context, _ = read_context(root)
    skills = "\n".join(f"  - {k}: {v}" for k, v in ANIMATION_SKILLS.items())
    client = anthropic.Anthropic()
    try:
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM.replace("{skills}", skills),
            output_config={"effort": "high", "format": {"type": "json_schema", "schema": PLAN_SCHEMA}},
            messages=[{"role": "user", "content": f"{context}\n\nIdea for the reel: {idea}"}],
        ) as stream:
            message = stream.get_final_message()
    except TypeError as e:
        if "authentication" not in str(e):
            raise
        raise SystemExit(
            "No Claude API credentials. Run `ant auth login` (or put ANTHROPIC_API_KEY in .env),\n"
            "or plan inside Claude Code with /reel, which needs no key."
        ) from e

    if message.stop_reason == "refusal":
        raise RuntimeError("Claude declined to plan this idea.")
    if message.stop_reason == "max_tokens":
        raise RuntimeError("The plan was cut off (max_tokens). Try a narrower idea.")
    text = next(b.text for b in message.content if b.type == "text")
    plan = json.loads(text)
    plan["idea"] = idea
    plan["slug"] = slugify(slug or plan.get("slug") or plan.get("title") or idea)
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description="Write videos/<slug>/plan.json from an idea with Claude.")
    parser.add_argument("idea")
    parser.add_argument("--slug", help="Folder name under videos/ (default: from the plan's title).")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing plan.json.")
    parser.add_argument(
        "--skip-about-me",
        action="store_true",
        help="Plan without brand/about_me/ (CLAUDE.md asks for the about-me interview first).",
    )
    args = parser.parse_args()
    root = workspace_root()

    try:
        from dotenv import load_dotenv

        load_dotenv(root / ".env")
    except ImportError:
        pass

    _, has_about = read_context(root)
    if not has_about and not args.skip_about_me:
        print(
            "brand/about_me/ is missing. Run the about-me interview first (see CLAUDE.md),\n"
            "or pass --skip-about-me to plan without it.",
            file=sys.stderr,
        )
        return 2

    plan = plan_idea(args.idea, args.slug, root)
    validate_plan(plan)
    out = root / "videos" / plan["slug"] / "plan.json"
    if out.exists() and not args.force:
        print(f"{out} already exists (use --force to overwrite)", file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Plan: {out} ({len(plan['beats'])} beats)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
