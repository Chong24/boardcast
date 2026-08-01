import React from "react";
import { Composition, registerRoot } from "remotion";
import { OpeningAnimation, OpeningAnimationProps } from "./OpeningAnimation";
import { BroadcastLandscape, BroadcastLandscapeProps } from "./BroadcastLandscape";
import { PodcastCover, PodcastCoverProps, DEFAULT_EP2_COVER } from "./PodcastCover";
import { openingProps, sampleCovers } from "./covers";

// ════════════════════════════════════════════════════════════
// 横屏播客 BroadcastLandscape —— 固定内容 / 动态内容约定
// ──────────────────────────────────────────────────────────
// 【固定内容】每期都一样，改一次全局生效，勿按单集传参：
const BROADCAST_FIXED = {
  channelName: "个人成长录",        // 频道名（替换头像/名字时改这里）
  handle: "个人成长录",             // @handle
  accent: "#4f8cff",                // 主题强调色
  avatar: "channel_avatar.jpg",     // 头像文件（public/ 下）——「认知漫游」品牌头像
  tagLeft: "个人观点·仅供参考",      // 左上角固定标签
  tagRight: ["认知觉醒", "提升自己", "思维模式"], // 右上角固定标签组
  volPrefix: "vol.",                // 期数前缀
  titleFont:
    "'Kaiti SC','STKaiti','Songti SC','SimSun',serif", // 标题审美字体
  // ── 固定开头（封面横移 + 开场白）──
  covers: sampleCovers,             // 横移封面素材（固定）
  todayIndex: 2,                    // 选中卡下标（固定中间）
  introPrefix: "今天我们来聊聊",     // 开场白前缀（固定）
  introDurationInFrames: 90,        // 开头段时长（固定 3s）
  audioSrc: "sample_audio.mp3",     // 播客音频（public/ 下，默认整集音频）
};

// 【动态内容】每集不同，由调用方（后端/页面）逐集传入：
//   episodeNumber : 期数
//   episodeTitle  : 本集标题
//   titleHighlight: 标题中需高亮的词（如 ["情商"]）
//   segments      : 播客文稿分段（仅切换字幕，{text,start,end,hook?}；start/end 为视频全局秒数，开场段不显示）
//   durationInFrames: 视频总帧数（= 开头段 + 正片时长）
// 以下仅为预览占位，真实渲染时覆盖：
const landscapeProps = {
  ...BROADCAST_FIXED,
  episodeNumber: 12,
  episodeTitle: "如何修炼情商",
  titleHighlight: ["情商"],
  segments: [
    { text: "前年我认识了一个特别会说话的姐姐", start: 9.5, end: 12.2 },
    { text: "她不是那种圆滑世故的人", start: 12.3, end: 14.8 },
    { text: "而是真的让人感觉很舒服", start: 14.9, end: 17.5, hook: true },
    { text: "对方想要渐渐离开", start: 18, end: 21 },
  ],
  durationInFrames: 660, // 开头 8s(240f) + 正片 ~14s
};

// 封面模板默认 props（仅 1 帧 = 静态图）
const coverProps: PodcastCoverProps = {
  ...DEFAULT_EP2_COVER,
};

const RemotionRoot: React.FC = () => {
  return (
    <>
      {/* 竖屏开场动画（原有） */}
      <Composition
        id="OpeningAnimation"
        component={OpeningAnimation}
        durationInFrames={openingProps.durationInFrames}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={openingProps as OpeningAnimationProps}
        calculateMetadata={({ props }) => ({
          durationInFrames: (props as OpeningAnimationProps).durationInFrames,
        })}
      />

      {/* 横屏播客视频（新增） */}
      <Composition
        id="BroadcastLandscape"
        component={BroadcastLandscape}
        durationInFrames={landscapeProps.durationInFrames}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={landscapeProps as BroadcastLandscapeProps}
        calculateMetadata={({ props }) => ({
          durationInFrames: (props as BroadcastLandscapeProps).durationInFrames,
        })}
      />

      {/* 播客封面模板（1920×1080 横屏 16:9 静态图，只换期数+标题） */}
      <Composition
        id="PodcastCover"
        component={PodcastCover}
        durationInFrames={1}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={coverProps as PodcastCoverProps}
      />

      {/* 播客封面模板（1440×1080 横屏 4:3 静态图） */}
      <Composition
        id="PodcastCover43"
        component={PodcastCover}
        durationInFrames={1}
        fps={30}
        width={1440}
        height={1080}
        defaultProps={coverProps as PodcastCoverProps}
      />

      {/* 播客封面模板（1080×1440 竖屏 3:4 静态图） */}
      <Composition
        id="PodcastCover34"
        component={PodcastCover}
        durationInFrames={1}
        fps={30}
        width={1080}
        height={1440}
        defaultProps={coverProps as PodcastCoverProps}
      />
    </>
  );
};

registerRoot(RemotionRoot);
