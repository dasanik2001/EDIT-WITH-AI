import React from "react";
import {
  AbsoluteFill,
  Audio,
  CalculateMetadataFunction,
  Freeze,
  OffthreadVideo,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
} from "remotion";
import type { Caption } from "@remotion/captions";
import { BrandCanvas } from "../components/BrandCanvas";
import { BigWordScreen } from "../components/BigWordScreen";
import { CodeLine, CodeWindow } from "../components/CodeWindow";
import { BarDatum, MetricBars } from "../components/MetricBars";
import { KineticCaption } from "../components/KineticCaption";

/**
 * Data-driven reel: tools/reel.py writes the props (beats timed to words_tight.json),
 * so a new video needs a plan.json, not a hand-written composition.
 */

export type BeatVisual =
  | { type: "title"; kicker?: string | null; lines: string[]; highlight: string }
  | { type: "code"; title: string; lines: CodeLine[] }
  | { type: "bars"; heading: string; items: BarDatum[]; maxValue?: number | null }
  | { type: "clip"; src: string; durationMs: number; skill?: string };

export interface TimedBeat {
  startMs: number;
  endMs: number;
  visual: BeatVisual;
}

export interface PlanReelProps {
  [key: string]: unknown;
  audio: string | null;
  durationMs: number;
  words: Caption[];
  beats: TimedBeat[];
}

export const PLAN_REEL_FPS = 30;

export const planReelDefaults: PlanReelProps = {
  audio: null,
  durationMs: 4000,
  words: [],
  beats: [
    {
      startMs: 0,
      endMs: 4000,
      visual: {
        type: "title",
        kicker: "tools/reel.py",
        lines: ["Idea in,", "reel out"],
        highlight: "reel",
      },
    },
  ],
};

export const calculatePlanReelMetadata: CalculateMetadataFunction<PlanReelProps> = ({ props }) => ({
  durationInFrames: Math.max(1, Math.ceil((props.durationMs / 1000) * PLAN_REEL_FPS)),
});

const msToFrame = (ms: number) => Math.round((ms / 1000) * PLAN_REEL_FPS);

/** A rendered animation-skill clip; holds its last frame if the beat outlasts it. */
const ClipVisual: React.FC<{ src: string; durationMs: number }> = ({ src, durationMs }) => {
  const frame = useCurrentFrame();
  const clipFrames = Math.max(1, msToFrame(durationMs) - 1);
  const video = <OffthreadVideo src={staticFile(src)} muted style={{ width: "100%", height: "100%" }} />;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {frame >= clipFrames ? <Freeze frame={clipFrames}>{video}</Freeze> : video}
    </AbsoluteFill>
  );
};

const BeatView: React.FC<{ visual: BeatVisual }> = ({ visual }) => {
  const frame = useCurrentFrame();
  // short fade-in so hard cuts between beats don't flash
  const opacity = interpolate(frame, [0, 4], [0, 1], { extrapolateRight: "clamp" });
  let body: React.ReactNode = null;
  switch (visual.type) {
    case "title":
      body = (
        <BigWordScreen kicker={visual.kicker ?? undefined} lines={visual.lines} highlightWord={visual.highlight} />
      );
      break;
    case "code":
      body = <CodeWindow title={visual.title} lines={visual.lines} />;
      break;
    case "bars":
      body = <MetricBars heading={visual.heading} items={visual.items} maxValue={visual.maxValue ?? undefined} />;
      break;
    case "clip":
      body = <ClipVisual src={visual.src} durationMs={visual.durationMs} />;
      break;
  }
  return <AbsoluteFill style={{ opacity }}>{body}</AbsoluteFill>;
};

export const PlanReel: React.FC<PlanReelProps> = ({ audio, words, beats }) => {
  const frame = useCurrentFrame();
  const nowMs = (frame / PLAN_REEL_FPS) * 1000;
  const current = beats.find((b) => nowMs >= b.startMs && nowMs < b.endMs);
  // brand captions are dark ink; on a full-bleed clip use the dark pill instead
  const variant = current?.visual.type === "clip" ? "pill" : "highlight";

  return (
    <BrandCanvas>
      {audio && <Audio src={staticFile(audio)} />}
      {beats.map((beat, i) => {
        const from = msToFrame(beat.startMs);
        const dur = Math.max(1, msToFrame(beat.endMs) - from);
        return (
          <Sequence key={i} from={from} durationInFrames={dur} name={`beat ${i + 1}: ${beat.visual.type}`}>
            <BeatView visual={beat.visual} />
          </Sequence>
        );
      })}
      {words.length > 0 && <KineticCaption captions={words} variant={variant} combineMs={650} />}
    </BrandCanvas>
  );
};
