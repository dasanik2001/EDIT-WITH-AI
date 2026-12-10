import React from "react";
import { Composition } from "remotion";
import type { Caption } from "@remotion/captions";
import { BrandMotionDemo } from "./compositions/BrandMotionDemo";
import { UrlShortenerReel } from "./compositions/UrlShortenerReel";
import { REEL_DURATION_FRAMES, REEL_FPS } from "./compositions/urlShortener/timing";
import { DataReel, calculateDataReelMetadata } from "./scenes/DataReel";
import type { ReelSpec } from "./scenes/schema";
import urlShortenerSpec from "../videos/url-shortener-reel/scenes.json";
import urlShortenerWords from "../videos/url-shortener-reel/audio/words_tight.json";

/** Studio preview spec: the URL shortener reel rebuilt from scenes.json. */
const dataReelDefault = {
  spec: {
    ...urlShortenerSpec,
    captions: { ...urlShortenerSpec.captions, words: urlShortenerWords },
  } as ReelSpec,
};

const emptyCaptions: Caption[] = [];

export const RemotionRoot: React.FC = () => {
  return (
    <>
      {/* Render any scenes.json: run tools/build_props.py, then pass --props. */}
      <Composition
        id="DataReel"
        component={DataReel}
        calculateMetadata={calculateDataReelMetadata}
        defaultProps={dataReelDefault}
        durationInFrames={300}
        fps={30}
        width={1080}
        height={1920}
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
