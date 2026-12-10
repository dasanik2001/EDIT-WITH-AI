import designJson from "../../brand/design.json";
import { FORMAT_SIZE, ReelSpec, Scene, TransitionKind } from "./schema";

const SCENE_TYPES = new Set([
  "title",
  "code",
  "bars",
  "flow",
  "compare",
  "stat",
  "list",
]);

export interface TimedScene {
  scene: Scene;
  index: number;
  /** Where the scene's content is anchored in the reel. */
  startFrame: number;
  /** Frames between this scene's start and the next scene's start. */
  durationFrames: number;
  /** Transition into this scene (frames); 0 for the first scene. */
  transitionIn: number;
  transitionKind: TransitionKind;
}

export interface Timeline {
  fps: number;
  width: number;
  height: number;
  durationInFrames: number;
  scenes: TimedScene[];
  /** Scenes held longer than brand max_hold with no internal motion cue. */
  warnings: string[];
}

const label = (scene: Scene, i: number) =>
  `scene ${i + 1}${scene.id ? ` ("${scene.id}")` : ""} [${scene.type}]`;

const norm = (t: string) => t.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");

/**
 * Returns a copy of the spec where every `atWords` is turned into `startMs`,
 * and `endMs` defaults to the last word's end plus 750 ms.
 */
export const resolveAnchors = (spec: ReelSpec): ReelSpec => {
  const words = spec.captions?.words ?? [];
  const tokens = words.map((w) => norm(w.text));
  let searchFrom = 0;
  let lastStartMs = 0;
  const scenes = spec.scenes.map((scene, i) => {
    if (typeof scene.startMs === "number") {
      lastStartMs = scene.startMs;
      while (searchFrom < words.length && words[searchFrom].startMs < scene.startMs) {
        searchFrom++;
      }
      return scene;
    }
    if (!scene.atWords) return scene;
    if (words.length === 0) {
      throw new Error(
        `${label(scene, i)}: atWords "${scene.atWords}" needs captions.words (run tools/build_props.py).`,
      );
    }
    const phrase = scene.atWords.split(/\s+/).map(norm).filter(Boolean);
    for (let w = searchFrom; w <= tokens.length - phrase.length; w++) {
      if (words[w].startMs < lastStartMs) continue;
      if (phrase.every((p, k) => tokens[w + k] === p)) {
        searchFrom = w + phrase.length;
        lastStartMs = words[w].startMs;
        return { ...scene, startMs: words[w].startMs };
      }
    }
    throw new Error(
      `${label(scene, i)}: atWords "${scene.atWords}" not found in the voiceover after the previous scene.`,
    );
  });
  const endMs =
    spec.endMs ?? (words.length ? words[words.length - 1].endMs + 750 : undefined);
  return { ...spec, scenes, endMs };
};

/** Throws a readable error for specs that can't be rendered. */
export const validateSpec = (spec: ReelSpec): void => {
  if (!spec || !Array.isArray(spec.scenes) || spec.scenes.length === 0) {
    throw new Error("Reel spec needs a non-empty `scenes` array.");
  }
  if (spec.format && !(spec.format in FORMAT_SIZE)) {
    throw new Error(`Unknown format "${spec.format}". Use 9x16, 16x9 or 1x1.`);
  }
  spec.scenes.forEach((scene, i) => {
    const where = label(scene, i);
    if (!SCENE_TYPES.has(scene.type)) {
      throw new Error(
        `${where}: unknown type. Use one of ${[...SCENE_TYPES].join(", ")}.`,
      );
    }
    const isLast = i === spec.scenes.length - 1;
    const next = spec.scenes[i + 1];
    const hasDuration = typeof scene.durationSec === "number";
    const hasStart = typeof scene.startMs === "number";
    if (hasDuration && scene.durationSec! <= 0) {
      throw new Error(`${where}: durationSec must be > 0.`);
    }
    if (!hasDuration) {
      const endKnown = isLast
        ? typeof spec.endMs === "number"
        : typeof next?.startMs === "number";
      if (!hasStart || !endKnown) {
        throw new Error(
          `${where}: give durationSec, or startMs/atWords with an anchor on the next scene` +
            (isLast ? " (or spec.endMs for the last scene)." : "."),
        );
      }
    }
    switch (scene.type) {
      case "title":
        if (!scene.lines?.length) throw new Error(`${where}: needs lines.`);
        if (!scene.highlight) throw new Error(`${where}: needs highlight.`);
        break;
      case "code":
        if (!scene.lines?.length) throw new Error(`${where}: needs lines.`);
        break;
      case "bars":
        if (!scene.items?.length) throw new Error(`${where}: needs items.`);
        break;
      case "flow":
        if (!scene.nodes || scene.nodes.length < 2) {
          throw new Error(`${where}: needs at least 2 nodes.`);
        }
        if (scene.edges && scene.edges.length !== scene.nodes.length - 1) {
          throw new Error(`${where}: edges must have nodes.length - 1 labels.`);
        }
        break;
      case "compare":
        if (!scene.left || !scene.right) {
          throw new Error(`${where}: needs left and right.`);
        }
        break;
      case "stat":
        if (typeof scene.value !== "number") {
          throw new Error(`${where}: value must be a number.`);
        }
        break;
      case "list":
        if (!scene.items?.length) throw new Error(`${where}: needs items.`);
        break;
    }
  });
};

/** Resolves seconds / word-anchored ms into frame ranges. */
export const buildTimeline = (input: ReelSpec): Timeline => {
  const spec = resolveAnchors(input);
  validateSpec(spec);
  const fps = spec.fps ?? 30;
  const { width, height } = FORMAT_SIZE[spec.format ?? "9x16"];
  const msToFrame = (ms: number) => Math.round((ms / 1000) * fps);
  const defaultTransition = spec.transition ?? "slide-left";
  const transitionFrames = spec.transitionFrames ?? 10;

  const scenes: TimedScene[] = [];
  let cursor = 0;
  spec.scenes.forEach((scene, i) => {
    const start =
      typeof scene.startMs === "number" ? msToFrame(scene.startMs) : cursor;
    if (start < cursor) {
      throw new Error(
        `${label(scene, i)}: startMs ${scene.startMs} is before the previous scene ends.`,
      );
    }
    // A gap before a startMs scene is absorbed by stretching the previous one.
    if (start > cursor && scenes.length > 0) {
      scenes[scenes.length - 1].durationFrames += start - cursor;
    }
    const next = spec.scenes[i + 1];
    let duration: number;
    if (typeof scene.durationSec === "number" && typeof next?.startMs !== "number") {
      duration = Math.round(scene.durationSec * fps);
    } else if (typeof next?.startMs === "number") {
      duration = msToFrame(next.startMs) - start;
    } else {
      duration = msToFrame(spec.endMs as number) - start;
    }
    if (duration < 1) {
      throw new Error(`${label(scene, i)}: resolves to ${duration} frames.`);
    }
    const kind = i === 0 ? "none" : (scene.transition ?? defaultTransition);
    scenes.push({
      scene,
      index: i,
      startFrame: start,
      durationFrames: duration,
      transitionIn: kind === "none" ? 0 : transitionFrames,
      transitionKind: kind,
    });
    cursor = start + duration;
  });

  // A transition can't be longer than half of either neighbouring scene.
  scenes.forEach((s, i) => {
    if (i === 0) return;
    const limit = Math.floor(
      Math.min(s.durationFrames, scenes[i - 1].durationFrames) / 2,
    );
    s.transitionIn = Math.min(s.transitionIn, limit);
    if (s.transitionIn === 0) s.transitionKind = "none";
  });

  let durationInFrames = cursor;
  if (typeof spec.endMs === "number") {
    durationInFrames = Math.max(durationInFrames, msToFrame(spec.endMs));
    const last = scenes[scenes.length - 1];
    last.durationFrames = durationInFrames - last.startFrame;
  }

  const maxHold = designJson.max_hold;
  const warnings = scenes
    .filter(
      (s) =>
        s.durationFrames / fps > maxHold * 2 &&
        (s.scene.type === "title" || s.scene.type === "stat"),
    )
    .map(
      (s) =>
        `${label(s.scene, s.index)} holds ${(s.durationFrames / fps).toFixed(1)}s ` +
        `on a static layout (brand max_hold ${maxHold}s). Consider splitting it.`,
    );

  return { fps, width, height, durationInFrames, scenes, warnings };
};

/**
 * Sequence length to hand to TransitionSeries so that each transition is
 * centred on the scene boundary and scene starts stay on their anchors.
 */
export const seriesDuration = (scenes: TimedScene[], i: number): number => {
  const before = Math.floor(scenes[i].transitionIn / 2);
  const nextIn = scenes[i + 1]?.transitionIn ?? 0;
  const after = nextIn - Math.floor(nextIn / 2);
  return scenes[i].durationFrames + before + after;
};
