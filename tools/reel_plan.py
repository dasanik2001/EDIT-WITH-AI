"""The plan.json format shared by tools/plan.py (writes it) and tools/reel.py (renders it).

plan.json
{
  "slug": "url-shortener",                      # folder under videos/
  "title": "How short links never collide",
  "idea": "...",                                 # optional, for the record
  "voice": {"provider": "edge", "voice": null},  # optional; reel.py flags override it
  "beats": [
    {"say": "How does a 7-character link handle billions of clicks?",
     "visual": {"type": "title", "kicker": "System design", "lines": ["Billions", "of clicks"], "highlight": "Billions"}},
    {"say": "...", "visual": {"type": "code", "title": "shorten.py", "lines": [{"text": "code = base62(n)", "kind": "add"}]}},
    {"say": "...", "visual": {"type": "bars", "heading": "Reads vs writes", "items": [{"label": "Reads", "value": 100}]}},
    {"say": "...", "visual": {"type": "skill", "skill": "graph", "spec": {"label": "Links", "values": [1, 3, 9]}}}
  ]
}
A skill visual may give its spec as an object ("spec") or as a JSON string ("spec_json").
"""

from __future__ import annotations

import json

# Quick animation skills in animation-skills/skills/ that render from a JSON spec with build.py.
# (/zach-d-films and /stick-figure are full-reel engines with their own voice, so they are not beat visuals.)
ANIMATION_SKILLS = {
    "graph": 'line graph that draws itself while one number counts up. spec: {"label", "values": [numbers], "labels": [..], "final", "prefix", "suffix", "dark"}',
    "minimalistic-graphics": 'black-and-white steps with a dot climbing them. spec: {"lines": ["line one.", "line two."], "steps": 3-7}',
    "dan-koe": 'hairline tree that splits at every step. spec: see the skill SKILL.md',
    "map-route": "3D city map with a route drawing itself and an ETA. spec: see the skill SKILL.md",
    "breakdown": "3D exploded view of a phone with labelled parts. spec: see the skill SKILL.md",
    "kurzgesagt": "flat-vector space scene with planets and labels. spec: see the skill SKILL.md",
    "low-poly": "PS1-style low-poly 3D scene. spec: see the skill SKILL.md",
    "minecraft": "voxel cottage building itself block by block. spec: see the skill SKILL.md",
}

VISUAL_TYPES = ("title", "code", "bars", "skill")

_str = {"type": "string"}

PLAN_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "slug": {"type": "string", "description": "short kebab-case folder name"},
        "title": _str,
        "beats": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "say": {"type": "string", "description": "narration for this beat, 1-2 sentences"},
                    "visual": {
                        "anyOf": [
                            {
                                "type": "object",
                                "properties": {
                                    "type": {"type": "string", "enum": ["title"]},
                                    "kicker": _str,
                                    "lines": {"type": "array", "items": _str},
                                    "highlight": _str,
                                },
                                "required": ["type", "lines", "highlight"],
                                "additionalProperties": False,
                            },
                            {
                                "type": "object",
                                "properties": {
                                    "type": {"type": "string", "enum": ["code"]},
                                    "title": _str,
                                    "lines": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "text": _str,
                                                "kind": {"type": "string", "enum": ["normal", "accent", "add"]},
                                            },
                                            "required": ["text", "kind"],
                                            "additionalProperties": False,
                                        },
                                    },
                                },
                                "required": ["type", "title", "lines"],
                                "additionalProperties": False,
                            },
                            {
                                "type": "object",
                                "properties": {
                                    "type": {"type": "string", "enum": ["bars"]},
                                    "heading": _str,
                                    "items": {
                                        "type": "array",
                                        "items": {
                                            "type": "object",
                                            "properties": {
                                                "label": _str,
                                                "value": {"type": "number"},
                                                "unit": _str,
                                                "series": {"type": "string", "enum": ["primary", "secondary"]},
                                            },
                                            "required": ["label", "value", "series"],
                                            "additionalProperties": False,
                                        },
                                    },
                                },
                                "required": ["type", "heading", "items"],
                                "additionalProperties": False,
                            },
                            {
                                "type": "object",
                                "properties": {
                                    "type": {"type": "string", "enum": ["skill"]},
                                    "skill": {"type": "string", "enum": list(ANIMATION_SKILLS)},
                                    "spec_json": {"type": "string", "description": "the skill's spec as a JSON string"},
                                },
                                "required": ["type", "skill", "spec_json"],
                                "additionalProperties": False,
                            },
                        ]
                    },
                },
                "required": ["say", "visual"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["slug", "title", "beats"],
    "additionalProperties": False,
}


class PlanError(ValueError):
    pass


def skill_spec(visual: dict) -> dict:
    if isinstance(visual.get("spec"), dict):
        return dict(visual["spec"])
    if isinstance(visual.get("spec_json"), str):
        try:
            spec = json.loads(visual["spec_json"])
        except json.JSONDecodeError as e:
            raise PlanError(f"skill spec_json is not valid JSON: {e}") from e
        if isinstance(spec, dict):
            return spec
    raise PlanError('a skill visual needs "spec" (object) or "spec_json" (JSON string)')


def validate_plan(plan: dict) -> None:
    """Raise PlanError with a readable message if the plan can't be rendered."""
    if not isinstance(plan.get("slug"), str) or not plan["slug"].strip():
        raise PlanError('plan needs a "slug"')
    beats = plan.get("beats")
    if not isinstance(beats, list) or not beats:
        raise PlanError('plan needs a non-empty "beats" list')
    for i, beat in enumerate(beats, 1):
        where = f"beat {i}"
        if not isinstance(beat.get("say"), str) or not beat["say"].strip():
            raise PlanError(f'{where}: "say" (the narration) is empty')
        v = beat.get("visual")
        if not isinstance(v, dict) or v.get("type") not in VISUAL_TYPES:
            raise PlanError(f'{where}: visual.type must be one of {", ".join(VISUAL_TYPES)}')
        t = v["type"]
        if t == "title":
            if not v.get("lines"):
                raise PlanError(f"{where}: a title needs lines")
            if not v.get("highlight"):
                raise PlanError(f"{where}: a title needs a highlight word")
        elif t == "code":
            if not v.get("lines"):
                raise PlanError(f"{where}: a code card needs lines")
        elif t == "bars":
            items = v.get("items") or []
            if not items or not all(isinstance(x.get("value"), (int, float)) for x in items):
                raise PlanError(f"{where}: bars need items with numeric values")
        elif t == "skill":
            if v.get("skill") not in ANIMATION_SKILLS:
                raise PlanError(f'{where}: skill must be one of {", ".join(ANIMATION_SKILLS)}')
            skill_spec(v)
