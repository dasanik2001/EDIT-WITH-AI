import React from "react";
import { Composition } from "remotion";
import type { Caption } from "@remotion/captions";
import { BrandMotionDemo } from "./compositions/BrandMotionDemo";
import { UrlShortenerReel } from "./compositions/UrlShortenerReel";
import {
  PLAN_REEL_FPS,
  PlanReel,
  calculatePlanReelMetadata,
  planReelDefaults,
} from "./compositions/PlanReel";
import { REEL_DURATION_FRAMES, REEL_FPS } from "./compositions/urlShortener/timing";

const emptyCaptions: Caption[] = [];

export const RemotionRoot: React.FC = () => {
  return (
    <>
      {/* Rendered by tools/reel.py from videos/<slug>/plan.json */}
      <Composition
        id="PlanReel"
        component={PlanReel}
        durationInFrames={120}
        fps={PLAN_REEL_FPS}
        width={1080}
        height={1920}
        defaultProps={planReelDefaults}
        calculateMetadata={calculatePlanReelMetadata}
      />
      <Composition
        id="UrlShortenerReel"
        component={UrlShortenerReel}
        durationInFrames={REEL_DURATION_FRAMES}
        fps={REEL_FPS}
        width={1080}
        height={1920}
      />
      <Composition
        id="BrandStarter-16x9"
        component={BrandMotionDemo}
        durationInFrames={220}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{
          captionVariant: "highlight" as const,
          captions: emptyCaptions,
        }}
      />
      <Composition
        id="BrandStarter-9x16"
        component={BrandMotionDemo}
        durationInFrames={220}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          captionVariant: "pill" as const,
          captions: emptyCaptions,
        }}
      />
    </>
  );
};
