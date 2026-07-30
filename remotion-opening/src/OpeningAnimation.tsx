import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export type Cover = {
  title: string;
  subtitle: string;
  emoji: string;
  from: string;
  to: string;
};

export type SubtitleSeg = {
  text: string;
  start: number;
  end: number;
  hook?: boolean;
};

export type OpeningAnimationProps = {
  channelName: string;
  handle: string;
  tagline?: string;
  covers?: Cover[];
  todayIndex?: number;
  todayTopic?: string;
  accent: string;
  gradientFrom: string;
  gradientTo: string;
  avatar?: string;
  episodeNumber?: number;
  tags?: string[];
  /** 中间横屏内容区背景图（16:9）。支持 http(s)/base64/staticFile */
  contentImage?: string;
  segments?: SubtitleSeg[];
  durationInFrames: number;
};

// 时间轴（帧，fps=30）
const TAGS_IN = [0, 14];
const HEADER_IN = [6, 22];
const TITLE_IN = [18, 38];
const CONTENT_IN = [32, 52];
const SUBTITLE_IN = [48, 66];
const WAVE_IN = [58, 74];

function splitTopic(topic: string): { head: string; tail: string } {
  const chars = Array.from(topic || "");
  if (chars.length <= 2) return { head: topic || "", tail: "" };
  const splitIdx = Math.max(1, Math.floor(chars.length * 0.45));
  return {
    head: chars.slice(0, splitIdx).join(""),
    tail: chars.slice(splitIdx).join(""),
  };
}

function isHttpOrData(url?: string) {
  return url ? /^https?:\/\//i.test(url) || /^data:/i.test(url) : false;
}

export const OpeningAnimation: React.FC<OpeningAnimationProps> = ({
  channelName,
  handle,
  tagline,
  covers,
  todayIndex = 0,
  todayTopic,
  accent,
  gradientFrom,
  gradientTo,
  avatar,
  episodeNumber,
  tags,
  contentImage,
  segments,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  const activeTopic = todayTopic || covers?.[todayIndex]?.title || "";
  const displayAvatar = avatar || "🎙️";
  const episode = episodeNumber ?? todayIndex + 1;
  const topTags = tags && tags.length > 0 ? tags : ["普通人的播客"];
  const cover = covers?.[todayIndex];

  const progress = (start: number, end: number) =>
    interpolate(frame, [start, end], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.cubic),
    });

  const tagsProg = progress(TAGS_IN[0], TAGS_IN[1]);
  const headerProg = progress(HEADER_IN[0], HEADER_IN[1]);
  const titleProg = progress(TITLE_IN[0], TITLE_IN[1]);
  const contentProg = progress(CONTENT_IN[0], CONTENT_IN[1]);
  const subtitleProg = progress(SUBTITLE_IN[0], SUBTITLE_IN[1]);
  const waveProg = progress(WAVE_IN[0], WAVE_IN[1]);

  const { head, tail } = splitTopic(activeTopic);

  const tSec = frame / fps;
  let activeSeg: SubtitleSeg | null = null;
  let segOpacity = 0;
  if (segments && segments.length > 0) {
    const seg = segments.find((s) => tSec >= s.start && tSec < s.end);
    if (seg) {
      activeSeg = seg;
      const fadeIn = Math.min(1, (tSec - seg.start) / 0.25);
      const fadeOut = Math.min(1, (seg.end - tSec) / 0.25);
      segOpacity = Math.max(0, Math.min(fadeIn, fadeOut));
    }
  }

  // 横屏区尺寸（16:9），宽度贴边 60px
  const contentW = width - 120;
  const contentH = Math.round(contentW * (9 / 16));
  const contentTop = 402;

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(180deg, ${gradientFrom} 0%, #111116 55%, ${gradientTo} 100%)`,
        fontFamily:
          "'PingFang SC','Microsoft YaHei','Hiragino Sans GB',sans-serif",
        overflow: "hidden",
        color: "#fff",
      }}
    >
      {/* 顶部标签条 */}
      <div
        style={{
          position: "absolute",
          top: 44,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "space-between",
          padding: "0 54px",
          opacity: tagsProg,
          transform: `translateY(${(1 - tagsProg) * -18}px)`,
        }}
      >
        {topTags.map((t, i) => (
          <div
            key={i}
            style={{
              fontSize: 22,
              fontWeight: 600,
              color: "rgba(255,255,255,0.55)",
              letterSpacing: 1,
            }}
          >
            {t}
          </div>
        ))}
      </div>

      {/* 博主信息 */}
      <div
        style={{
          position: "absolute",
          top: 96,
          left: 0,
          right: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          opacity: headerProg,
          transform: `translateY(${(1 - headerProg) * 24}px)`,
        }}
      >
        <div
          style={{
            width: 88,
            height: 88,
            borderRadius: "50%",
            background:
              "linear-gradient(145deg, rgba(255,255,255,0.14), rgba(255,255,255,0.05))",
            border: `2.5px solid ${accent}66`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: 46,
            boxShadow: `0 0 26px ${accent}33`,
          }}
        >
          {displayAvatar}
        </div>
        <div
          style={{
            marginTop: 12,
            fontSize: 34,
            fontWeight: 900,
            color: "#fff",
            letterSpacing: 1,
          }}
        >
          {channelName}
        </div>
        <div
          style={{
            marginTop: 3,
            fontSize: 20,
            fontWeight: 600,
            color: "rgba(255,255,255,0.55)",
          }}
        >
          @{handle}
        </div>
        {tagline ? (
          <div
            style={{
              marginTop: 4,
              fontSize: 18,
              fontWeight: 500,
              color: "rgba(255,255,255,0.42)",
            }}
          >
            {tagline}
          </div>
        ) : null}
      </div>

      {/* 标题区：vol + 本集标题 */}
      <div
        style={{
          position: "absolute",
          top: 292,
          left: 60,
          right: 60,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          textAlign: "center",
        }}
      >
        <div
          style={{
            fontSize: 24,
            fontWeight: 800,
            color: "rgba(255,255,255,0.55)",
            letterSpacing: 3,
            marginBottom: 8,
            opacity: titleProg,
            transform: `translateY(${(1 - titleProg) * 16}px)`,
          }}
        >
          vol.{episode.toString().padStart(2, "0")}
        </div>
        <div
          style={{
            fontSize: 60,
            fontWeight: 900,
            lineHeight: 1.15,
            textShadow: "0 5px 30px rgba(0,0,0,0.5)",
            opacity: titleProg,
            transform: `translateY(${(1 - titleProg) * 26}px)`,
          }}
        >
          <span style={{ color: "#fff" }}>{head}</span>
          <span style={{ color: accent }}>{tail}</span>
        </div>
      </div>

      {/* 中间横屏内容区（16:9） */}
      <div
        style={{
          position: "absolute",
          top: contentTop,
          left: 60,
          width: contentW,
          height: contentH,
          borderRadius: 24,
          overflow: "hidden",
          opacity: contentProg,
          transform: `translateY(${(1 - contentProg) * 30}px) scale(${0.94 + 0.06 * contentProg})`,
          boxShadow: `0 14px 50px rgba(0,0,0,0.45), inset 0 0 0 1px rgba(255,255,255,0.08)`,
          background: "#0a0a10",
        }}
      >
        {/* 背景：优先 contentImage，否则用本期封面渐变 */}
        {contentImage && isHttpOrData(contentImage) ? (
          <Img
            src={contentImage}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        ) : contentImage ? (
          <Img
            src={staticFile(contentImage)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        ) : (
          <div
            style={{
              width: "100%",
              height: "100%",
              background:
                cover
                  ? `linear-gradient(135deg, ${cover.from} 0%, ${cover.to} 100%)`
                  : `linear-gradient(135deg, ${accent}33 0%, ${gradientTo} 100%)`,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              padding: 40,
            }}
          >
            <div style={{ fontSize: 96, marginBottom: 18, opacity: 0.95 }}>
              {cover?.emoji || "🎙️"}
            </div>
            <div
              style={{
                fontSize: 40,
                fontWeight: 900,
                color: "#fff",
                textAlign: "center",
                lineHeight: 1.25,
                textShadow: "0 3px 20px rgba(0,0,0,0.35)",
              }}
            >
              {activeTopic}
            </div>
            {cover?.subtitle ? (
              <div
                style={{
                  marginTop: 12,
                  fontSize: 24,
                  fontWeight: 600,
                  color: "rgba(255,255,255,0.75)",
                }}
              >
                {cover.subtitle}
              </div>
            ) : null}
          </div>
        )}

        {/* 播放按钮小图标（装饰） */}
        <div
          style={{
            position: "absolute",
            bottom: 16,
            right: 18,
            width: 44,
            height: 44,
            borderRadius: "50%",
            background: "rgba(0,0,0,0.45)",
            backdropFilter: "blur(6px)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: 18,
          }}
        >
          ▶
        </div>
      </div>

      {/* 字幕：放在横屏区下方 */}
      <div
        style={{
          position: "absolute",
          top: contentTop + contentH + 32,
          left: 50,
          right: 50,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          minHeight: 130,
          opacity: subtitleProg * segOpacity,
          transform: `translateY(${(1 - subtitleProg) * 30}px) scale(${0.96 + 0.04 * subtitleProg})`,
        }}
      >
        <div
          style={{
            fontSize: 54,
            fontWeight: 900,
            color: activeSeg?.hook ? accent : "#fff",
            textAlign: "center",
            lineHeight: 1.42,
            maxWidth: width * 0.86,
            textShadow: activeSeg?.hook
              ? `0 0 28px ${accent}66`
              : "0 3px 18px rgba(0,0,0,0.55)",
          }}
        >
          {activeSeg?.text || ""}
        </div>
      </div>

      {/* 音频波形 */}
      <Waveform
        frame={frame}
        width={width}
        height={height}
        accent={accent}
        opacity={waveProg}
      />
    </AbsoluteFill>
  );
};

const Waveform: React.FC<{
  frame: number;
  width: number;
  height: number;
  accent: string;
  opacity: number;
}> = ({ frame, width, height, accent, opacity }) => {
  const barCount = 46;
  const barW = 8;
  const gap = 5;
  const totalW = barCount * (barW + gap) - gap;
  const startX = (width - totalW) / 2;
  const centerIdx = (barCount - 1) / 2;

  const bars = Array.from({ length: barCount }, (_, i) => {
    const dist = Math.abs(i - centerIdx) / centerIdx;
    const envelope = Math.max(0, 1 - Math.pow(dist, 1.6));
    const t1 = Math.sin(frame * 0.28 + i * 0.45);
    const t2 = Math.sin(frame * 0.14 + i * 0.85);
    const t3 = Math.sin(frame * 0.07 + i * 1.2);
    const movement = 0.55 + 0.45 * ((t1 + t2 * 0.6 + t3 * 0.3) / 1.9);
    const h = 12 + 78 * envelope * movement;
    const isCenter = envelope > 0.7;
    return { h, isCenter };
  });

  return (
    <div
      style={{
        position: "absolute",
        top: height - 172,
        left: startX,
        width: totalW,
        height: 110,
        display: "flex",
        alignItems: "center",
        gap,
        opacity,
        transform: `translateY(${(1 - opacity) * 20}px)`,
      }}
    >
      {bars.map((bar, i) => (
        <div
          key={i}
          style={{
            width: barW,
            height: bar.h,
            borderRadius: 99,
            background: bar.isCenter
              ? `linear-gradient(180deg, ${accent} 0%, ${accent}99 100%)`
              : "rgba(255,255,255,0.35)",
            boxShadow: bar.isCenter ? `0 0 14px ${accent}66` : "none",
          }}
        />
      ))}
    </div>
  );
};
