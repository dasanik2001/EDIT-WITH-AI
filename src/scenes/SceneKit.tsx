import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BRAND, EASE, SPRING } from "../brand/tokens";
import { ArchNode } from "../compositions/urlShortener/StagePrimitives";
import type {
  CompareScene,
  FlowScene,
  ListScene,
  StatScene,
} from "./schema";

/**
 * New brand-styled scene layouts for the data-driven reel. They fill their
 * parent box (position: absolute; inset: 0), so DataReel decides the safe
 * area. Each takes the scene's length in frames to pace its reveals.
 */

type Orientation = "vertical" | "horizontal";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

const Heading: React.FC<{ text: string; size?: number }> = ({ text, size = 56 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: SPRING.crisp });
  return (
    <div
      style={{
        fontFamily: BRAND.fonts.title,
        fontWeight: 800,
        fontSize: size,
        lineHeight: 1.05,
        letterSpacing: "-0.02em",
        color: BRAND.text,
        textAlign: "center",
        transform: `translateY(${(1 - enter) * 16}px)`,
        opacity: enter,
      }}
    >
      {text}
    </div>
  );
};

const Fill: React.FC<{ children: React.ReactNode; gap?: number; pad?: string }> = ({
  children,
  gap = 28,
  pad = "0 56px",
}) => (
  <div
    style={{
      position: "absolute",
      inset: 0,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      padding: pad,
      gap,
    }}
  >
    {children}
  </div>
);

/** Frame at which reveal step i of n happens, spread over the first 60%. */
const stepFrame = (i: number, n: number, duration: number) =>
  n <= 1 ? 0 : Math.round(6 + (i / (n - 1)) * Math.max(0, duration * 0.6 - 6));

const usePop = (at: number) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: Math.max(0, frame - at), fps, config: SPRING.crisp }) *
    (frame >= at ? 1 : 0);
};

const Connector: React.FC<{
  orientation: Orientation;
  progress: number;
  label?: string;
  color: string;
}> = ({ orientation, progress, label, color }) => {
  const vertical = orientation === "vertical";
  const len = vertical ? 64 : 90;
  const p = Math.max(0, Math.min(1, progress));
  const live = p > 0;
  return (
    <div
      style={{
        position: "relative",
        width: vertical ? "100%" : len,
        height: vertical ? len : 24,
        flexShrink: 0,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          width: vertical ? 4 : "100%",
          height: vertical ? "100%" : 4,
          borderRadius: 4,
          backgroundColor: live ? `${color}40` : `${BRAND.text}20`,
        }}
      />
      {live && p < 1 && (
        <div
          style={{
            position: "absolute",
            top: vertical ? p * (len - 18) : 3,
            left: vertical ? undefined : p * (len - 18),
            width: 18,
            height: 18,
            borderRadius: 999,
            backgroundColor: color,
            border: `3px solid ${BRAND.background}`,
          }}
        />
      )}
      {label && (
        <div
          style={{
            position: "absolute",
            ...(vertical ? { left: "54%" } : { top: -38 }),
            fontFamily: BRAND.fonts.mono,
            fontSize: 21,
            fontWeight: 600,
            whiteSpace: "nowrap",
            color: live ? color : `${BRAND.text}77`,
            backgroundColor: BRAND.background,
            padding: "2px 8px",
            borderRadius: 8,
          }}
        >
          {label}
        </div>
      )}
    </div>
  );
};

export const FlowView: React.FC<{
  scene: FlowScene;
  duration: number;
  orientation: Orientation;
}> = ({ scene, duration, orientation }) => {
  const frame = useCurrentFrame();
  const n = scene.nodes.length;
  const vertical = orientation === "vertical";
  return (
    <Fill gap={vertical ? 24 : 40}>
      {scene.heading && <Heading text={scene.heading} size={vertical ? 58 : 52} />}
      <div
        style={{
          display: "flex",
          flexDirection: vertical ? "column" : "row",
          alignItems: "center",
          width: "100%",
          justifyContent: "center",
        }}
      >
        {scene.nodes.map((node, i) => {
          const at = stepFrame(i, n, duration);
          const pop = usePop(at);
          const nextAt = stepFrame(i + 1, n, duration);
          const travel = interpolate(frame, [at + 4, nextAt], [0, 1], clamp);
          const isLatest = frame >= at && (i === n - 1 || frame < nextAt);
          return (
            <React.Fragment key={i}>
              <div
                style={{
                  width: vertical ? "100%" : `${Math.floor(100 / n) - 4}%`,
                  opacity: pop,
                  transform: `scale(${0.92 + pop * 0.08})`,
                }}
              >
                <ArchNode
                  title={node.title}
                  subtitle={node.subtitle ?? ""}
                  accent={node.accent ?? (isLatest ? "violet" : "ink")}
                />
              </div>
              {i < n - 1 && (
                <Connector
                  orientation={orientation}
                  progress={travel}
                  label={scene.edges?.[i]}
                  color={BRAND.accent}
                />
              )}
            </React.Fragment>
          );
        })}
      </div>
    </Fill>
  );
};

export const CompareView: React.FC<{
  scene: CompareScene;
  duration: number;
  orientation: Orientation;
}> = ({ scene, duration, orientation }) => {
  const frame = useCurrentFrame();
  const vertical = orientation === "vertical";
  const rightAt = Math.round(duration * 0.3);
  const verdictAt = Math.round(duration * 0.6);
  const leftPop = usePop(4);
  const rightPop = usePop(rightAt);
  const verdict = scene.winner && frame >= verdictAt;
  const side = (key: "left" | "right", pop: number) => {
    const node = scene[key];
    const loses = verdict && scene.winner !== key;
    const wins = verdict && scene.winner === key;
    return (
      <div
        style={{
          flex: 1,
          width: vertical ? "100%" : undefined,
          opacity: pop * (loses ? 0.4 : 1),
          transform: `scale(${(0.92 + pop * 0.08) * (wins ? 1.04 : 1)})`,
        }}
      >
        <ArchNode
          title={node.title}
          subtitle={node.subtitle ?? ""}
          accent={node.accent ?? (wins ? "teal" : "ink")}
        />
      </div>
    );
  };
  return (
    <Fill gap={32}>
      {scene.heading && <Heading text={scene.heading} />}
      <div
        style={{
          display: "flex",
          flexDirection: vertical ? "column" : "row",
          alignItems: "center",
          gap: 24,
          width: "100%",
        }}
      >
        {side("left", leftPop)}
        <div
          style={{
            fontFamily: BRAND.fonts.mono,
            fontWeight: 700,
            fontSize: 30,
            color: BRAND.accent,
            opacity: rightPop,
          }}
        >
          vs
        </div>
        {side("right", rightPop)}
      </div>
    </Fill>
  );
};

export const StatView: React.FC<{ scene: StatScene; duration: number }> = ({
  scene,
  duration,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: SPRING.crisp });
  const countEnd = Math.min(Math.round(duration * 0.5), fps * 1.4);
  const progress = interpolate(frame, [4, Math.max(5, countEnd)], [0, 1], {
    ...clamp,
    easing: EASE.land,
  });
  const decimals = scene.decimals ?? (Number.isInteger(scene.value) ? 0 : 2);
  const shown = (scene.value * progress).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return (
    <Fill gap={24}>
      {scene.kicker && (
        <div
          style={{
            fontFamily: BRAND.fonts.mono,
            fontSize: 24,
            fontWeight: 600,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: BRAND.accent,
            border: `2px solid ${BRAND.accent}33`,
            backgroundColor: `${BRAND.accent}10`,
            padding: "8px 18px",
            borderRadius: 999,
          }}
        >
          {scene.kicker}
        </div>
      )}
      <div
        style={{
          fontFamily: BRAND.fonts.title,
          fontWeight: 800,
          fontSize: 190,
          lineHeight: 1,
          letterSpacing: "-0.04em",
          color: progress >= 1 ? BRAND.accent : BRAND.text,
          transform: `scale(${0.9 + enter * 0.1})`,
          fontVariantNumeric: "tabular-nums",
          whiteSpace: "nowrap",
        }}
      >
        {scene.prefix ?? ""}
        {shown}
        <span style={{ fontSize: 110 }}>{scene.unit ?? ""}</span>
      </div>
      <div
        style={{
          fontFamily: BRAND.fonts.body,
          fontWeight: 700,
          fontSize: 44,
          color: BRAND.text,
          textAlign: "center",
          opacity: enter,
        }}
      >
        {scene.label}
      </div>
    </Fill>
  );
};

export const ListView: React.FC<{ scene: ListScene; duration: number }> = ({
  scene,
  duration,
}) => {
  const frame = useCurrentFrame();
  const n = scene.items.length;
  return (
    <Fill gap={34} pad="0 80px">
      <Heading text={scene.heading} />
      <div style={{ display: "flex", flexDirection: "column", gap: 20, width: "100%" }}>
        {scene.items.map((item, i) => {
          const at = stepFrame(i, n, duration);
          const pop = usePop(at);
          const isLatest = frame >= at && (i === n - 1 || frame < stepFrame(i + 1, n, duration));
          return (
            <div
              key={i}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 22,
                padding: "18px 24px",
                borderRadius: 18,
                backgroundColor: "#FFFFFF",
                border: `3px solid ${isLatest ? BRAND.accent : `${BRAND.text}22`}`,
                opacity: pop,
                transform: `translateX(${(1 - pop) * 40}px)`,
              }}
            >
              <span
                style={{
                  fontFamily: BRAND.fonts.mono,
                  fontWeight: 700,
                  fontSize: 28,
                  minWidth: 44,
                  height: 44,
                  borderRadius: 12,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  color: "#FFFFFF",
                  backgroundColor: isLatest ? BRAND.accent : BRAND.text,
                }}
              >
                {scene.numbered ? i + 1 : "→"}
              </span>
              <span
                style={{
                  fontFamily: BRAND.fonts.body,
                  fontWeight: 700,
                  fontSize: 38,
                  lineHeight: 1.2,
                  color: BRAND.text,
                }}
              >
                {item}
              </span>
            </div>
          );
        })}
      </div>
    </Fill>
  );
};
