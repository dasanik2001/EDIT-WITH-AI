import React from "react";
import {
  Audio,
  CalculateMetadataFunction,
  staticFile,
  useCurrentFrame,
} from "remotion";
import {
  TransitionPresentation,
  TransitionSeries,
  linearTiming,
} from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import { BrandCanvas } from "../components/BrandCanvas";
import { BigWordScreen } from "../components/BigWordScreen";
import { CodeWindow } from "../components/CodeWindow";
import { MetricBars } from "../components/MetricBars";
import { KineticCaption } from "../components/KineticCaption";
import { TopStageBar } from "../compositions/urlShortener/StagePrimitives";
import { CompareView, FlowView, ListView, StatView } from "./SceneKit";
import { ReelFormat, ReelSpec, Scene, TransitionKind } from "./schema";
import { buildTimeline, seriesDuration } from "./timeline";

type Orientation = "vertical" | "horizontal";

/**
 * Safe box for scene content. Vertical reels keep content between the
 * platform's top UI and the caption band (captions sit above the bottom 31%).
 * The original brand components (title/code/bars) already pad for captions,
 * so on 16:9 and 1:1 they get the full frame.
 */
const stageBox = (
  format: ReelFormat,
  scene: Scene,
  hasProgress: boolean,
): React.CSSProperties => {
  const legacy = scene.type === "title" || scene.type === "code" || scene.type === "bars";
  if (format === "9x16") {
    return { position: "absolute", left: 0, right: 0, top: hasProgress ? 210 : 170, bottom: 690 };
  }
  if (legacy) {
    return { position: "absolute", left: 0, right: 0, top: hasProgress ? 70 : 0, bottom: 0 };
  }
  const bottom = format === "16x9" ? 360 : 380;
  return { position: "absolute", left: 40, right: 40, top: hasProgress ? 110 : 40, bottom };
};

const SceneView: React.FC<{
  scene: Scene;
  duration: number;
  orientation: Orientation;
}> = ({ scene, duration, orientation }) => {
  switch (scene.type) {
    case "title":
      return (
        <BigWordScreen kicker={scene.kicker} lines={scene.lines} highlightWord={scene.highlight} />
      );
    case "code":
      return (
        <CodeWindow
          title={scene.title}
          framesPerLine={scene.framesPerLine}
          lines={scene.lines.map((l) => (typeof l === "string" ? { text: l } : l))}
        />
      );
    case "bars":
      return <MetricBars heading={scene.heading} items={scene.items} maxValue={scene.maxValue} />;
    case "flow":
      return <FlowView scene={scene} duration={duration} orientation={orientation} />;
    case "compare":
      return <CompareView scene={scene} duration={duration} orientation={orientation} />;
    case "stat":
      return <StatView scene={scene} duration={duration} />;
    case "list":
      return <ListView scene={scene} duration={duration} />;
  }
};

const presentationFor = (
  kind: TransitionKind,
): TransitionPresentation<Record<string, unknown>> | null => {
  switch (kind) {
    case "fade":
      return fade() as TransitionPresentation<Record<string, unknown>>;
    case "slide-left":
      return slide({ direction: "from-right" }) as TransitionPresentation<Record<string, unknown>>;
    case "slide-up":
      return slide({ direction: "from-bottom" }) as TransitionPresentation<Record<string, unknown>>;
    case "wipe":
      return wipe({ direction: "from-left" }) as TransitionPresentation<Record<string, unknown>>;
    default:
      return null;
  }
};

const ProgressBar: React.FC<{ stages: string[]; starts: Array<{ from: number; stage?: number }> }> = ({
  stages,
  starts,
}) => {
  const frame = useCurrentFrame();
  let active = 0;
  for (const s of starts) {
    if (frame >= s.from && typeof s.stage === "number") active = s.stage;
  }
  return <TopStageBar stages={stages} activeStage={active} />;
};

/**
 * Props are `{ spec }` rather than the spec itself: Remotion shallow-merges
 * --props over defaultProps, so a flat spec would inherit keys (captions,
 * progress, audio) from the Studio default.
 */
export interface DataReelProps {
  spec: ReelSpec;
  [key: string]: unknown;
}

export const DataReel: React.FC<DataReelProps> = ({ spec }) => {
  const timeline = buildTimeline(spec);
  const format = spec.format ?? "9x16";
  const orientation: Orientation = format === "9x16" ? "vertical" : "horizontal";
  const stages = spec.progress?.stages;
  const words = spec.captions?.words ?? [];

  return (
    <BrandCanvas>
      {spec.audio && <Audio src={staticFile(spec.audio)} />}

      <TransitionSeries>
        {timeline.scenes.flatMap((t, i) => {
          const items: React.ReactNode[] = [];
          const presentation = presentationFor(t.transitionKind);
          if (i > 0 && presentation && t.transitionIn > 0) {
            items.push(
              <TransitionSeries.Transition
                key={`t-${i}`}
                presentation={presentation}
                timing={linearTiming({ durationInFrames: t.transitionIn })}
              />,
            );
          }
          items.push(
            <TransitionSeries.Sequence
              key={t.scene.id ?? `s-${i}`}
              durationInFrames={seriesDuration(timeline.scenes, i)}
            >
              <div style={stageBox(format, t.scene, Boolean(stages))}>
                <SceneView
                  scene={t.scene}
                  duration={t.durationFrames}
                  orientation={orientation}
                />
              </div>
            </TransitionSeries.Sequence>,
          );
          return items;
        })}
      </TransitionSeries>

      {stages && (
        <ProgressBar
          stages={stages}
          starts={timeline.scenes.map((t) => ({ from: t.startFrame, stage: t.scene.stage }))}
        />
      )}

      {words.length > 0 && (
        <KineticCaption
          captions={words}
          variant={spec.captions?.variant ?? "highlight"}
          combineMs={spec.captions?.combineMs ?? 650}
        />
      )}
    </BrandCanvas>
  );
};

/** Sizes the composition from the spec, so `--props=scenes.json` is all a render needs. */
export const calculateDataReelMetadata: CalculateMetadataFunction<DataReelProps> = ({
  props,
}) => {
  const t = buildTimeline(props.spec);
  t.warnings.forEach((w) => console.warn(`[DataReel] ${w}`));
  return {
    durationInFrames: t.durationInFrames,
    fps: t.fps,
    width: t.width,
    height: t.height,
  };
};
