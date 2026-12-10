import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BRAND, EASE, SPRING } from "../../brand/tokens";

export const STAGE_BOX: React.CSSProperties = {
  position: "absolute",
  top: 205,
  left: 56,
  right: 56,
  height: 920,
  display: "flex",
  flexDirection: "column",
  justifyContent: "center",
  alignItems: "center",
};

export interface TopBarProps {
  activeStage: number; // index into stages
  stages?: string[];
}

const DEFAULT_STAGES = ["User", "LB", "Base62", "DB", "Cache", "302"];

/** Compact top system-architecture breadcrumb staying clear of Reels top UI. */
export const TopStageBar: React.FC<TopBarProps> = ({
  activeStage,
  stages = DEFAULT_STAGES,
}) => {
  const STAGES = stages;
  return (
    <div
      style={{
        position: "absolute",
        top: 118,
        left: 48,
        right: 48,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "12px 18px",
        borderRadius: 16,
        backgroundColor: "rgba(244, 242, 236, 0.92)",
        border: `2px solid ${BRAND.text}18`,
      }}
    >
      {STAGES.map((label, idx) => {
        const isCurrent = idx === activeStage;
        const isDone = idx < activeStage;
        return (
          <React.Fragment key={label}>
            <div
              style={{
                fontFamily: BRAND.fonts.mono,
                fontSize: 22,
                fontWeight: 600,
                padding: "6px 12px",
                borderRadius: 10,
                backgroundColor: isCurrent
                  ? BRAND.accent
                  : isDone
                    ? `${BRAND.accent2}20`
                    : "transparent",
                color: isCurrent
                  ? "#FFFFFF"
                  : isDone
                    ? BRAND.accent2
                    : `${BRAND.text}66`,
              }}
            >
              {label}
            </div>
            {idx < STAGES.length - 1 && (
              <span
                style={{
                  fontFamily: BRAND.fonts.mono,
                  fontSize: 18,
                  color: `${BRAND.text}33`,
                }}
              >
                →
              </span>
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
};

export interface ArchNodeProps {
  title: string;
  subtitle: string;
  accent?: "violet" | "teal" | "ink" | "error";
  dimmed?: boolean;
  scale?: number;
  width?: number | string;
}

/** Crisp architectural box node with clean padding and zero overlap. */
export const ArchNode: React.FC<ArchNodeProps> = ({
  title,
  subtitle,
  accent = "ink",
  dimmed = false,
  scale = 1,
  width = "100%",
}) => {
  const borderColor =
    accent === "violet"
      ? BRAND.accent
      : accent === "teal"
        ? BRAND.accent2
        : accent === "error"
          ? "#DC2626"
          : BRAND.text;

  const badgeBg =
    accent === "violet"
      ? `${BRAND.accent}14`
      : accent === "teal"
        ? `${BRAND.accent2}16`
        : accent === "error"
          ? "#FEE2E2"
          : "#FFFFFF";

  return (
    <div
      style={{
        width,
        padding: "20px 26px",
        borderRadius: 20,
        backgroundColor: badgeBg,
        border: `3px solid ${borderColor}`,
        boxShadow: "0 12px 30px rgba(30, 25, 46, 0.08)",
        opacity: dimmed ? 0.35 : 1,
        transform: `scale(${scale})`,
        display: "flex",
        flexDirection: "column",
        gap: 6,
      }}
    >
      <div
        style={{
          fontFamily: BRAND.fonts.title,
          fontWeight: 800,
          fontSize: 34,
          color: accent === "error" ? "#991B1B" : BRAND.text,
          lineHeight: 1.1,
        }}
      >
        {title}
      </div>
      <div
        style={{
          fontFamily: BRAND.fonts.mono,
          fontSize: 22,
          fontWeight: 500,
          color:
            accent === "violet"
              ? BRAND.accent
              : accent === "teal"
                ? BRAND.accent2
                : accent === "error"
                  ? "#B91C1C"
                  : `${BRAND.text}AA`,
          lineHeight: 1.25,
        }}
      >
        {subtitle}
      </div>
    </div>
  );
};

export interface PacketConnectorProps {
  active: boolean;
  progress: number; // 0..1
  label?: string;
  color?: string;
  height?: number;
}

/** Vertical animated flow connector showing live packet movement between nodes. */
export const PacketConnector: React.FC<PacketConnectorProps> = ({
  active,
  progress,
  label,
  color = BRAND.accent,
  height = 72,
}) => {
  const clamped = Math.max(0, Math.min(1, progress));
  return (
    <div
      style={{
        position: "relative",
        height,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          width: 4,
          height: "100%",
          backgroundColor: active ? `${color}40` : `${BRAND.text}20`,
          borderRadius: 4,
        }}
      />
      {active && (
        <div
          style={{
            position: "absolute",
            top: clamped * (height - 18),
            width: 18,
            height: 18,
            borderRadius: 999,
            backgroundColor: color,
            border: "3px solid #F4F2EC",
          }}
        />
      )}
      {label && (
        <div
          style={{
            position: "absolute",
            left: "54%",
            fontFamily: BRAND.fonts.mono,
            fontSize: 21,
            fontWeight: 600,
            color: active ? color : `${BRAND.text}77`,
            whiteSpace: "nowrap",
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

export const usePopScale = (delayFrames = 0) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = Math.max(0, frame - delayFrames);
  const s = spring({ frame: local, fps, config: SPRING.crisp });
  return interpolate(s, [0, 1], [0.92, 1], { easing: EASE.land });
};
