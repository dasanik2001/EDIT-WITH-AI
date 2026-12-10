"""Turn a videos/<slug>/scenes.json into Remotion input props for the DataReel composition.

Inlines the caption words file, checks the voiceover exists in public/, writes
videos/<slug>/renders/props.json and prints (or runs) the render command.

  python tools/build_props.py videos/url-shortener-reel/scenes.json
  python tools/build_props.py videos/url-shortener-reel/scenes.json --render
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from audio_utils import workspace_root

SCENE_TYPES = {"title", "code", "bars", "flow", "compare", "stat", "list"}


def build(spec_path: Path) -> tuple[dict, list[str]]:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    warnings: list[str] = []

    scenes = spec.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise SystemExit(f"{spec_path}: needs a non-empty 'scenes' array.")
    for i, scene in enumerate(scenes):
        if scene.get("type") not in SCENE_TYPES:
            raise SystemExit(
                f"{spec_path}: scene {i + 1} has type {scene.get('type')!r}; "
                f"use one of {', '.join(sorted(SCENE_TYPES))}."
            )

    captions = spec.get("captions") or {}
    words_file = captions.get("file")
    if words_file:
        words_path = (spec_path.parent / words_file).resolve()
        if not words_path.exists():
            raise SystemExit(f"Caption words file not found: {words_path}")
        captions["words"] = json.loads(words_path.read_text(encoding="utf-8"))
        del captions["file"]
        spec["captions"] = captions

    audio = spec.get("audio")
    if audio and not (workspace_root() / "public" / audio).exists():
        warnings.append(
            f"public/{audio} is missing; the render will fail until it exists "
            "(or remove 'audio' from the spec for a silent preview)."
        )

    uses_words = any("atWords" in s for s in scenes)
    if uses_words and not captions.get("words"):
        raise SystemExit("Scenes use 'atWords' but the spec has no captions.file / captions.words.")

    return spec, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("spec", help="Path to scenes.json")
    parser.add_argument("--out", help="Props output path (default: <video>/renders/props.json)")
    parser.add_argument("--render", action="store_true", help="Run remotion render afterwards")
    parser.add_argument("--video-out", help="MP4 path (default: <video>/renders/<slug>.mp4)")
    args = parser.parse_args()

    spec_path = Path(args.spec).resolve()
    spec, warnings = build(spec_path)

    video_dir = spec_path.parent
    out = Path(args.out).resolve() if args.out else video_dir / "renders" / "props.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    # DataReel takes {"spec": ...} so Studio defaults never leak into a render.
    out.write_text(json.dumps({"spec": spec}, ensure_ascii=False), encoding="utf-8")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(f"Wrote {out}")

    video_out = Path(args.video_out).resolve() if args.video_out else video_dir / "renders" / f"{video_dir.name}.mp4"
    npx = shutil.which("npx") or "npx"
    cmd = [npx, "remotion", "render", "src/index.ts", "DataReel", str(video_out), f"--props={out}"]
    print("Render with:\n  " + " ".join(cmd))
    if args.render:
        return subprocess.call(cmd, cwd=workspace_root())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
