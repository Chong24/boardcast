import React from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  interpolate,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { Cover, sampleCovers } from "./covers";

export type SubtitleSeg = {
  text: string;
  start: number;
  end: number;
  hook?: boolean;
};

export type BroadcastLandscapeProps = {
  channelName: string;
  handle: string;
  accent: string;
  avatar?: string;
  tagLeft?: string;
  tagRight?: string[];
  // ── 每期标题 ──
  episodeNumber?: number;       // 期数，如 12 → 渲染 "vol.12"
  volPrefix?: string;           // 期数前缀，默认 "vol."
  episodeTitle?: string;        // 本集标题，如 "如何修炼情商"
  titleHighlight?: string[];    // 标题中需高亮的词，如 ["情商"]
  titleFont?: string;           // 标题可选独立字体（审美字体）
  segments?: SubtitleSeg[];
  durationInFrames: number;
  // ── 固定开头（封面横移 + 开场白）──
  covers?: Cover[];            // 封面横移素材，默认 sampleCovers（固定）
  todayIndex?: number;         // 选中卡下标，默认中间
  introDurationInFrames?: number; // 开头段帧数，默认 240（8s，固定）
  introPrefix?: string;        // 开场白前缀，默认 "今天我们来聊聊"
  // ── 音频 ──
  audioSrc?: string;           // 播客音频文件（public/ 下），默认 sample_audio.mp3
  introAudioSrc?: string;      // 固定开场白配音（public/ 下），有则开头段播放、正片音频顺延
};

// ── 固定首页入场动画帧范围（30fps，相对开场段结束后）──
const TAGS_IN = [0, 18];
const AVATAR_IN = [4, 26];
const NAME_IN = [18, 36];
const TITLE_IN = [22, 40];
const WAVE_IN = [28, 44];
const SUBTITLE_IN = [36, 56];

function isHttpOrData(url?: string) {
  return url ? /^https?:\/\//i.test(url) || /^data:/i.test(url) : false;
}

// 把标题按高亮词拆成带色 span
function renderHighlighted(
  text: string,
  highlights?: string[],
  accent: string = "#fff"
): React.ReactNode {
  if (!highlights || highlights.length === 0) return text;
  const escaped = highlights.map((h) =>
    h.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
  );
  const re = new RegExp(`(${escaped.join("|")})`, "g");
  const parts = text.split(re);
  return parts.map((part, i) =>
    highlights.includes(part) ? (
      <span key={i} style={{ color: accent, textShadow: `0 0 22px ${accent}66` }}>
        {part}
      </span>
    ) : (
      <span key={i}>{part}</span>
    )
  );
}

// ═══════════════════════════════════════════════════
//  细波形线 — 参考图：细横线 + 小波形跳动
// ═══════════════════════════════════════════════════
const ThinWaveform: React.FC<{
  frame: number;
  accent: string;
  opacity: number;
}> = ({ frame, accent, opacity }) => {
  const barCount = 90;
  const gap = 3;

  return (
    <div
      style={{
        position: "relative",
        height: 62,                  // 固定高度！容器不随 bar 伸缩 → 基线永不动
        display: "flex",
        alignItems: "flex-end",     // 底部对齐：bar 从固定底边向上生长
        justifyContent: "center",
        gap,
        opacity,
        // 入场缩放从底部展开（不位移）
        transform: `scaleY(${0.55 + 0.45 * opacity})`,
        transformOrigin: "bottom",
      }}
    >
      {/* 固定基线：紧贴底部，永远不动 */}
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: 2,
          background: "rgba(255,255,255,0.18)",
          borderRadius: 2,
        }}
      />
      {Array.from({ length: barCount }, (_, i) => {
        const centerIdx = (barCount - 1) / 2;
        const dist = Math.abs(i - centerIdx) / centerIdx;
        // 饱满包络：中心最高、向两侧平滑衰减，但边缘仍保留足够振幅（≥0.42）→ 左右都在动
        const envelope = 0.42 + 0.58 * Math.exp(-Math.pow(dist, 2) * 3);
        // 每根 bar 的稳定随机“性格”(0..1)：决定各自基准振幅，制造随机美
        const seed = Math.sin(i * 12.9898) * 43758.5453;
        const rnd = seed - Math.floor(seed);
        const weight = 0.3 + 0.7 * rnd;
        // 全局能量（音量呼吸感）：所有 bar 共用，整体同步起伏
        const energy =
          0.55 + 0.3 * Math.sin(frame * 0.15) + 0.15 * Math.sin(frame * 0.37);
        // 每根 bar 的独立韵律（说话质感）：相邻 bar 节奏不同，但底边固定、只动顶部
        const local = 0.5 + 0.5 * Math.sin(frame * 0.25 + i * 0.55);
        // 时间门控：部分 bar 在低谷时归零 → 允许“没有高度”，随机错落
        const gate = Math.max(0, Math.sin(frame * 0.2 + i * 0.9));
        // 综合：全局能量主导 + 局部细节 + 随机性格 + 时间门控
        const t = energy * 0.6 + local * 0.4;
        const h = 2 + 50 * envelope * weight * t * gate; // gate→0 时归零（仅显示基线）
        const isCenter =
          i === Math.floor(centerIdx) || i === Math.ceil(centerIdx);
        return (
          <div
            key={i}
            style={{
              width: isCenter ? 5 : 2,
              height: h,
              borderRadius: 2,
              background: isCenter ? accent : "rgba(255,255,255,0.9)",
              boxShadow:
                i === Math.floor(centerIdx)
                  ? `0 0 6px ${accent}aa`
                  : "none",
            }}
          />
        );
      })}
    </div>
  );
};

// 根据标题关键词自动选一个 emoji 作为今日封面图标
function pickEmoji(title: string): string {
  const map: [RegExp, string][] = [
    [/情商|情绪|沟通|人际|说话|舒服|离开|关系/, "🧠"],
    [/成长|自律|习惯|努力|提升|自己|修炼/, "🌱"],
    [/认知|思维|思考|逻辑|觉醒|观点/, "💡"],
    [/财富|理财|钱|投资|攒钱|搞钱|贫穷/, "💰"],
    [/焦虑|压力|内耗|疲惫|孤独|自由|内卷/, "🌿"],
    [/爱情|亲密|婚姻|结婚|分手/, "💗"],
    [/学习|读书|知识|书|认知/, "📚"],
    [/职场|工作|事业|换行|岁|跳槽/, "💼"],
  ];
  for (const [re, emo] of map) if (re.test(title)) return emo;
  return "🎙️";
}

// ═══════════════════════════════════════════════════
//  固定开头：封面横移 carousel + 开场白
//  多张话题封面从右滑入 → 选中卡居中发光 → 开口"今天我们来聊聊【标题】"
//  转场：选中卡放大淡出，固定首页淡入
// ═══════════════════════════════════════════════════
const IntroSequence: React.FC<{
  frame: number;
  covers: Cover[];
  todayIndex: number;
  accent: string;
  introEnd: number;
  introPrefix: string;
  episodeTitle?: string;
  width: number;
  height: number;
}> = ({
  frame,
  covers,
  todayIndex,
  accent,
  introEnd,
  introPrefix,
  episodeTitle,
  width,
  height,
}) => {
  const CARD_W = 340;
  const CARD_H = 460;
  const SPACING = 80;
  const n = covers.length;
  const selectedCenter = todayIndex * (CARD_W + SPACING) + CARD_W / 2;
  const endX = width / 2 - selectedCenter;      // 选中卡居中时的 row 左偏移
  const startX = endX + width * 0.65;            // 从右侧屏外滑入

  const moveEnd = introEnd - 24;                // 横移在转场前 24f 到位
  const translateX = interpolate(frame, [0, moveEnd], [startX, endX], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });

  // 开场段整体在最后淡出（短开头：最后 18f）
  const layerOpacity = interpolate(
    frame,
    [introEnd - 18, introEnd],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  // 转场：选中卡放大淡出（短开头：最后 24f）
  const selScale = interpolate(frame, [introEnd - 24, introEnd], [1.08, 2.6], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const selOpacity = interpolate(frame, [introEnd - 24, introEnd], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // 开场白字幕：开场段中后期浮现，临近结束淡出（适配短开头 3s）
  const lineIn = interpolate(frame, [introEnd - 50, introEnd - 32], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const lineOut = interpolate(frame, [introEnd - 12, introEnd - 2], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const lineOpacity = lineIn * lineOut;

  return (
    <AbsoluteFill
      style={{
        background: "#000",
        fontFamily:
          "'PingFang SC','Microsoft YaHei','Hiragino Sans GB',sans-serif",
        color: "#fff",
        opacity: layerOpacity,
        zIndex: 10,
      }}
    >
      {/* 封面横移行 */}
      <div
        style={{
          position: "absolute",
          top: "50%",
          left: translateX,
          transform: "translateY(-50%)",
          display: "flex",
          gap: SPACING,
        }}
      >
        {covers.map((c, i) => {
          const isSel = i === todayIndex;
          return (
            <div
              key={i}
              style={{
                width: CARD_W,
                height: CARD_H,
                borderRadius: 24,
                background: `linear-gradient(145deg, ${c.from}, ${c.to})`,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                gap: 20,
                opacity: isSel ? selOpacity : 0.32,
                transform: isSel
                  ? `scale(${selScale * (1 + 0.015 * Math.sin(frame * 0.12))})`
                  : "scale(0.82)",
                transformOrigin: "center",
                boxShadow: isSel
                  ? `0 0 ${70 + 30 * (0.5 + 0.5 * Math.sin(frame * 0.12))}px ${accent}aa, inset 0 0 0 2px ${accent}`
                  : "none",
                flexShrink: 0,
              }}
            >
              <div
                style={{
                  fontSize: 96,
                  transform: isSel
                    ? `scale(${1 + 0.06 * Math.sin(frame * 0.16)})`
                    : "scale(1)",
                }}
              >
                {c.emoji}
              </div>
              <div
                style={{
                  fontSize: 34,
                  fontWeight: 800,
                  color: "#fff",
                  textAlign: "center",
                  padding: "0 18px",
                  lineHeight: 1.25,
                }}
              >
                {c.title}
              </div>
              <div style={{ fontSize: 22, color: "rgba(255,255,255,0.72)" }}>
                {c.subtitle}
              </div>
            </div>
          );
        })}
      </div>

      {/* 背景微呼吸光晕：随开场段轻微明暗，避免死板 */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(circle at 50% 50%, ${accent}22 0%, transparent 60%)`,
          opacity: 0.4 + 0.3 * (0.5 + 0.5 * Math.sin(frame * 0.1)),
          pointerEvents: "none",
        }}
      />

      {/* 开场白字幕 */}
      {episodeTitle ? (
        <div
          style={{
            position: "absolute",
            bottom: 130,
            left: 0,
            right: 0,
            display: "flex",
            justifyContent: "center",
            opacity: lineOpacity,
            transform: `translateY(${(1 - lineIn) * 18}px) scale(${0.86 + 0.14 * lineIn})`,
          }}
        >
          <span
            style={{
              fontSize: 56,
              fontWeight: 700,
              color: "#fff",
              textAlign: "center",
              textShadow: `0 3px 24px rgba(0,0,0,0.85), 0 0 30px ${accent}55`,
              letterSpacing: 1,
            }}
          >
            {introPrefix}
            <span style={{ color: accent }}>{episodeTitle}</span>
          </span>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

// ═══════════════════════════════════════════════════
//  BroadcastLandscape — 横屏播客视频（1:1 复刻参考图）
//
//  结构：固定开头(封面横移+开场白) → 转场 → 固定首页(标签/头像/标题/波形/字幕)
//  尺寸全部按参考图像素测量值设定（1826×972 → 缩放至 1920×1080）
// ═══════════════════════════════════════════════════
export const BroadcastLandscape: React.FC<BroadcastLandscapeProps> = ({
  channelName,
  handle,
  accent,
  avatar,
  tagLeft,
  tagRight,
  episodeNumber,
  volPrefix,
  episodeTitle,
  titleHighlight,
  titleFont,
  segments,
  durationInFrames,
  covers,
  todayIndex,
  introDurationInFrames,
  introPrefix,
  audioSrc,
  introAudioSrc,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  const introEnd = introDurationInFrames ?? 240;
  const homeFrame = Math.max(0, frame - introEnd); // 固定首页段的局部帧
  const baseCovers = covers && covers.length > 0 ? covers : sampleCovers;
  // 动态「今日主题」封面插入到列表中间，使选中卡左右均有其他封面环绕（而非末尾）
  const insertIdx = Math.floor(baseCovers.length / 2);
  const allCovers = episodeTitle
    ? [
        ...baseCovers.slice(0, insertIdx),
        {
          emoji: pickEmoji(episodeTitle),
          title: episodeTitle,
          subtitle: `今日主题 · ${(volPrefix ?? "vol.") + (episodeNumber ?? "")}`,
          from: accent,
          to: "#0a0c14",
        },
        ...baseCovers.slice(insertIdx),
      ]
    : baseCovers;
  // 选中逻辑：动态「今日主题」封面插入在中间，始终选中它；否则用外部 todayIndex 或中间卡
  const hasDynamicCover = !!episodeTitle && allCovers.length > baseCovers.length;
  const selToday = hasDynamicCover
    ? insertIdx
    : (todayIndex ?? Math.floor(allCovers.length / 2));
  const introLine = introPrefix ?? "今天我们来聊聊";

  const displayAvatar = avatar || "\u{1F3A4}"; // 🎙️
  const leftTag = tagLeft || "\u4E2A\u4EBA\u89C2\u70B9\u00B7\u4EC5\u4F9B\u53C2\u8003";
  const rightTags =
    tagRight && tagRight.length > 0
      ? tagRight
      : ["\u8BA4\u77E5\u89C9\u9192", "\u63D0\u534D\u81EA\u5DF1", "\u601D\u7EF4\u6A21\u5F0F"];

  // ── 动画进度（固定首页段基于 homeFrame）──
  const p = (start: number, end: number) =>
    interpolate(homeFrame, [start, end], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.cubic),
    });

  const tagProg = p(TAGS_IN[0], TAGS_IN[1]);
  const avatarProg = p(AVATAR_IN[0], AVATAR_IN[1]);
  const nameProg = p(NAME_IN[0], NAME_IN[1]);
  const titleProg = p(TITLE_IN[0], TITLE_IN[1]);
  const waveProg = p(WAVE_IN[0], WAVE_IN[1]);
  const subtitleProg = p(SUBTITLE_IN[0], SUBTITLE_IN[1]);

  // ── 当前字幕段（正文局部时间轴，与延迟后的正片音频对齐；开头段不显示）──
  // 关键：正片音频经 <Sequence from={introEnd}> 延迟到开头段结束后才播，
  // 因此字幕必须用 homeFrame（= frame - introEnd）而非全局 frame 来匹配，
  // 否则字幕会比语音整段提前一个开头段（约 3s）而出现错位。
  const inHome = frame >= introEnd;
  const tSec = homeFrame / fps;
  let activeSeg: SubtitleSeg | null = null;
  let segOpacity = 0;
  if (inHome && segments && segments.length > 0) {
    const seg = segments.find((s) => tSec >= s.start && tSec < s.end);
    if (seg) {
      activeSeg = seg;
      const fadeIn = Math.min(1, (tSec - seg.start) / 0.25);
      const fadeOut = Math.min(1, (seg.end - tSec) / 0.25);
      segOpacity = Math.max(0, Math.min(fadeIn, fadeOut));
    }
  }

  const padX = 70;

  const hasRealAvatar =
    avatar &&
    (isHttpOrData(avatar) ||
      (!avatar.startsWith("http") && !avatar.startsWith("data")));

  // ══════════════════════════════════════════════
  //  尺寸常量（像素级对齐参考图）
  // ══════════════════════════════════════════════
  const TAG_FONT_SIZE = 28;
  const AVATAR_SIZE = 340;
  const AVATAR_TOP = 90;
  const NAME_FONT_SIZE = 40;
  const NAME_TOP = AVATAR_TOP + AVATAR_SIZE + 34;
  const TITLE_TOP = NAME_TOP + 76;
  const TITLE_FONT_SIZE = 46;
  const DEFAULT_TITLE_FONT =
    "'Kaiti SC','STKaiti','Songti SC','SimSun',serif";
  const WAVE_WIDTH_PCT = 80;
  const WAVE_TOP = 680;
  const SUBTITLE_FONT_SIZE = 56;
  const SUBTITLE_TOP_PCT = 0.73;

  return (
    <AbsoluteFill
      style={{
        background: "#000",
        fontFamily:
          "'PingFang SC','Microsoft YaHei','Hiragino Sans GB',sans-serif",
        overflow: "hidden",
        color: "#fff",
      }}
    >
      {/* ─────────── ① 顶部标签条 ─────────── */}
      <div
        style={{
          position: "absolute",
          top: 36,
          left: 0,
          right: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          paddingLeft: padX,
          paddingRight: padX,
          opacity: tagProg,
          transform: `translateY(${(1 - tagProg) * -8}px)`,
        }}
      >
        <span style={{ fontSize: TAG_FONT_SIZE, fontWeight: 500, color: "#fff", letterSpacing: 1.5 }}>
          {leftTag}
        </span>
        <span style={{ fontSize: TAG_FONT_SIZE, fontWeight: 500, color: "#fff", letterSpacing: 1.5 }}>
          {rightTags.join("  \u2502  ")}
        </span>
      </div>

      {/* ─────────── ② 大头像（居中） ─────────── */}
      <div
        style={{
          position: "absolute",
          top: AVATAR_TOP,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
          opacity: avatarProg,
          transform: `translateY(${(1 - avatarProg) * 20}px) scale(${0.92 + 0.08 * avatarProg})`,
        }}
      >
        {hasRealAvatar ? (
          <Img
            src={isHttpOrData(avatar!) ? avatar! : staticFile(avatar!)}
            style={{ width: AVATAR_SIZE, height: AVATAR_SIZE, borderRadius: "50%", objectFit: "cover" }}
          />
        ) : (
          <div
            style={{
              width: AVATAR_SIZE,
              height: AVATAR_SIZE,
              borderRadius: "50%",
              background: "#fff",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: AVATAR_SIZE * 0.45,
              color: "#000",
            }}
          >
            {displayAvatar}
          </div>
        )}
      </div>

      {/* ─────────── ③ 频道名（头像正下方，居中） ─────────── */}
      <div
        style={{
          position: "absolute",
          top: NAME_TOP,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
          opacity: nameProg,
          transform: `translateY(${(1 - nameProg) * 14}px)`,
        }}
      >
        <span style={{ fontSize: NAME_FONT_SIZE, fontWeight: 700, color: "#fff", letterSpacing: 6 }}>
          {channelName}
        </span>
      </div>

      {/* ─────────── ③-a 每期标题（vol.X + 高亮标题） ─────────── */}
      <div
        style={{
          position: "absolute",
          top: TITLE_TOP,
          left: 0,
          right: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 10,
          opacity: titleProg,
          transform: `translateY(${(1 - titleProg) * 16}px)`,
        }}
      >
        {/* 期数 */}
        {episodeNumber != null && (
          <span
            style={{
              fontSize: 36,
              fontWeight: 800,
              color: accent,
              fontFamily: titleFont || DEFAULT_TITLE_FONT,
              letterSpacing: 2,
              textShadow: `0 0 20px ${accent}44`,
              whiteSpace: "nowrap",
            }}
          >
            {volPrefix || "vol."}{episodeNumber}
          </span>
        )}
        {/* 标题正文（支持高亮词） */}
        {episodeTitle && (
          <span
            style={{
              fontSize: TITLE_FONT_SIZE,
              fontWeight: 700,
              color: "#fff",
              fontFamily: titleFont || DEFAULT_TITLE_FONT,
              letterSpacing: 2,
              textAlign: "center",
              lineHeight: 1.35,
              textShadow: "0 2px 20px rgba(0,0,0,0.6)",
              maxWidth: "80%",
            }}
          >
            {renderHighlighted(episodeTitle, titleHighlight, accent)}
          </span>
        )}
      </div>

      {/* ─────────── ④ 波形图 ─────────── */}
      <div
        style={{
          position: "absolute",
          top: WAVE_TOP,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
          opacity: waveProg,
        }}
      >
        <div style={{ width: `${WAVE_WIDTH_PCT}%` }}>
          <ThinWaveform frame={frame} accent={accent} opacity={1} />
        </div>
      </div>

      {/* ─────────── ④ 超大字幕 ─────────── */}
      <div
        style={{
          position: "absolute",
          top: height * SUBTITLE_TOP_PCT,
          left: padX,
          right: padX,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          minHeight: 170,
          opacity: subtitleProg * segOpacity,
          transform: `translateY(${(1 - subtitleProg) * 20}px) scale(${0.94 + 0.06 * subtitleProg})`,
        }}
      >
        <span
          style={{
            fontSize: SUBTITLE_FONT_SIZE,
            fontWeight: 900,
            color: activeSeg?.hook ? accent : "#fff",
            textAlign: "center",
            lineHeight: 1.3,
            textShadow: activeSeg?.hook ? `0 0 36px ${accent}88` : "0 3px 24px rgba(0,0,0,0.85)",
          }}
        >
          {activeSeg?.text || ""}
        </span>
      </div>

      {/* ─────────── 固定开头层（封面横移 + 开场白）─────────── */}
      <IntroSequence
        frame={frame}
        covers={allCovers}
        todayIndex={selToday}
        accent={accent}
        introEnd={introEnd}
        introPrefix={introLine}
        episodeTitle={episodeTitle}
        width={width}
        height={height}
      />

      {/* ─────────── 音轨 ─────────── */}
      {/* 固定开场白配音：若有 introAudioSrc，开头段播放；同时延迟正片音频到开头段结束后 */}
      {introAudioSrc ? (
        <Audio src={isHttpOrData(introAudioSrc) ? introAudioSrc : staticFile(introAudioSrc)} />
      ) : null}
      {/* 播客正片音频：
          - 有开场白配音时 → 延迟到开头段结束后开始（Sequence），避免与开场白重叠
          - 无开场白配音时 → 从头就播（不套 Sequence）
      */}
      {introAudioSrc ? (
        <Sequence from={introEnd}>
          <Audio src={isHttpOrData(audioSrc) ? audioSrc! : staticFile(audioSrc || "sample_audio.mp3")} />
        </Sequence>
      ) : (
        <Audio src={isHttpOrData(audioSrc) ? audioSrc! : staticFile(audioSrc || "sample_audio.mp3")} />
      )}
    </AbsoluteFill>
  );
};
