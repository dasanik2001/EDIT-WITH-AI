import type { Caption } from "@remotion/captions";
import type { BarDatum } from "../components/MetricBars";
import type { CodeLine } from "../components/CodeWindow";
import type { CaptionVariant } from "../components/KineticCaption";

/**
 * Scene JSON: one file describes a whole reel. The `DataReel` composition
 * renders it with the brand components, so a new video needs a JSON file,
 * not new TSX.
 *
 * Timing: give every scene either `durationSec`, or a start anchor:
 * `startMs`, or `atWords` (a phrase from the voiceover, resolved against
 * captions.words). An anchored scene runs until the next scene's start; the
 * last one runs for `durationSec` or until `endMs` (default: last word + 0.75s).
 */

export type ReelFormat = "9x16" | "16x9" | "1x1";

export type TransitionKind =
  | "none"
  | "fade"
  | "slide-left"
  | "slide-up"
  | "wipe";

export type NodeAccent = "violet" | "teal" | "ink" | "error";

export interface NodeSpec {
  title: string;
  subtitle?: string;
  accent?: NodeAccent;
}

interface SceneBase {
  /** Optional id, used in error messages and as the React key. */
  id?: string;
  /** Scene length in seconds. Required unless `startMs` is used. */
  durationSec?: number;
  /** Absolute start in the reel (ms), e.g. a word onset from words_tight.json. */
  startMs?: number;
  /**
   * Start on a spoken phrase instead of a number, e.g. "Instead, pull".
   * Matched (case and punctuation ignored) in captions.words after the
   * previous scene's start, and resolved to that word's startMs.
   */
  atWords?: string;
  /** Transition INTO this scene from the previous one. Default: spec.transition. */
  transition?: TransitionKind;
  /** Index into `spec.progress.stages` to highlight in the top bar. */
  stage?: number;
}

/** Big editorial headline with one Hyper Violet word (BigWordScreen). */
export interface TitleScene extends SceneBase {
  type: "title";
  kicker?: string;
  lines: string[];
  highlight: string;
}

/** Fira Code editor/CLI card with line-by-line reveal (CodeWindow). */
export interface CodeScene extends SceneBase {
  type: "code";
  title: string;
  lines: Array<string | CodeLine>;
  framesPerLine?: number;
}

/** Horizontal bar comparison (MetricBars). Values must be real. */
export interface BarsScene extends SceneBase {
  type: "bars";
  heading: string;
  items: BarDatum[];
  maxValue?: number;
}

/** Vertical architecture flow: nodes revealed in order with packet connectors. */
export interface FlowScene extends SceneBase {
  type: "flow";
  heading?: string;
  nodes: NodeSpec[];
  /** Label for the connector after node i (length nodes.length - 1). */
  edges?: string[];
}

/** Two options side by side / stacked with a "vs" divider. */
export interface CompareScene extends SceneBase {
  type: "compare";
  heading?: string;
  left: NodeSpec;
  right: NodeSpec;
  /** Which side wins; it gets emphasised once revealed. */
  winner?: "left" | "right";
}

/** One big number counting up, with a label. */
export interface StatScene extends SceneBase {
  type: "stat";
  value: number;
  prefix?: string;
  unit?: string;
  decimals?: number;
  label: string;
  kicker?: string;
}

/** Heading plus a short list revealed item by item. */
export interface ListScene extends SceneBase {
  type: "list";
  heading: string;
  items: string[];
  /** Number the items instead of using bullets. */
  numbered?: boolean;
}

export type Scene =
  | TitleScene
  | CodeScene
  | BarsScene
  | FlowScene
  | CompareScene
  | StatScene
  | ListScene;

export type SceneType = Scene["type"];

export interface ReelSpec {
  /** Free-form title; only used for the Studio label and error messages. */
  title?: string;
  format?: ReelFormat;
  fps?: number;
  /** Voiceover file inside public/, e.g. "audio/my-reel.mp3". */
  audio?: string;
  captions?: {
    /** Word timings in @remotion/captions shape (words_tight.json). */
    words?: Caption[];
    /**
     * Path to words_tight.json relative to the spec file. Inlined into
     * `words` by tools/build_props.py, ignored by the composition itself.
     */
    file?: string;
    variant?: CaptionVariant;
    combineMs?: number;
  };
  /** Optional breadcrumb across the top; scenes pick a step with `stage`. */
  progress?: { stages: string[] };
  /** Default transition between scenes. */
  transition?: TransitionKind;
  /** Transition length in frames. Default 10. */
  transitionFrames?: number;
  /** Absolute end of the reel in ms (e.g. last word end + padding). */
  endMs?: number;
  scenes: Scene[];
  /** Index signature so the spec can be passed as Remotion input props. */
  [key: string]: unknown;
}

export const FORMAT_SIZE: Record<ReelFormat, { width: number; height: number }> = {
  "9x16": { width: 1080, height: 1920 },
  "16x9": { width: 1920, height: 1080 },
  "1x1": { width: 1080, height: 1080 },
};
