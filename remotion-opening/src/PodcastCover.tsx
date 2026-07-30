import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";

/* ─────────────── 播客通用封面模板（竖屏） ───────────────
 *
 * 1080 × 1920 竖屏封面（9:16），与 BroadcastLandscape 视频风格统一。
 * 只有两处动态内容（每期不同）：
 *   • episodeNumber  — 期数（如 1 → vol.1）
 *   • episodeTitle   — 本集标题
 *   • titleHighlight — 标题中需要高亮的词（可选）
 *
 * 其余全部固定：频道名 / 头像 / accent 色 / 标签 / 标语 / 装饰。
 *
 * 渲染命令：
 *   npx remotion still PodcastCover --frame=0 --output=cover.png \
 *     --props='{"episodeNumber":1,"episodeTitle":"如何修炼情商","titleHighlight":["情商"]}'
 */

interface PodcastCoverProps {
  /** 期数 */
  episodeNumber?: number;
  /** 本集标题 */
  episodeTitle?: string;
  /** 标题中需高亮的词（可选） */
  titleHighlight?: string[];
  /** 频道名（固定） */
  channelName?: string;
  /** 头像路径（public/ 下，固定） */
  avatar?: string;
  /** 主题色（固定） */
  accent?: string;
  /** 期数前缀（固定） */
  volPrefix?: string;
}

export const PodcastCover: React.FC<PodcastCoverProps> = ({
  episodeNumber = 1,
  episodeTitle = "",
  titleHighlight = [],
  channelName = "个人成长录",
  avatar = "channel_avatar.jpg",
  accent = "#4f8cff",
  volPrefix = "vol.",
}) => {
  const W = 1080;
  const H = 1920;

  // 高亮渲染：把标题拆成片段，匹配到的词用 accent 色
  const parts = React.useMemo(() => {
    if (!titleHighlight.length || !episodeTitle) {
      return [{ text: episodeTitle, highlight: false }];
    }
    let text = episodeTitle;
    const segments: { text: string; highlight: boolean }[] = [];
    const sorted = [...titleHighlight].sort((a, b) => b.length - a.length);
    const pattern = new RegExp(`(${sorted.map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "g");
    let lastIndex = 0;
    let match;
    while ((match = pattern.exec(text)) !== null) {
      if (match.index > lastIndex) {
        segments.push({ text: text.slice(lastIndex, match.index), highlight: false });
      }
      segments.push({ text: match[0], highlight: true });
      lastIndex = pattern.lastIndex;
    }
    if (lastIndex < text.length) {
      segments.push({ text: text.slice(lastIndex), highlight: false });
    }
    return segments.length ? segments : [{ text: episodeTitle, highlight: false }];
  }, [episodeTitle, titleHighlight]);

  return (
    <AbsoluteFill
      style={{
        width: W,
        height: H,
        background: `linear-gradient(160deg, #0a0c14 0%, #0c1124 42%, #111827 100%)`,
        fontFamily: "'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', sans-serif",
        overflow: "hidden",
        position: "relative",
      }}
    >
      {/* ═══════ 背景巨大期数水印 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: "6%",
          left: "50%",
          transform: "translateX(-50%)",
          fontSize: 460,
          fontWeight: 900,
          fontFamily: "'Kaiti SC','STKaiti','Songti SC','SimSun',serif",
          color: "#ffffff",
          opacity: 0.04,
          letterSpacing: 4,
          whiteSpace: "nowrap",
          pointerEvents: "none",
          userSelect: "none",
        }}
      >
        {volPrefix}{episodeNumber}
      </div>

      {/* ═══════ 背景光晕层 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: "20%",
          left: "50%",
          transform: "translateX(-50%)",
          width: 620,
          height: 620,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accent}18 0%, transparent 70%)`,
          filter: "blur(70px)",
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: "-6%",
          right: "-4%",
          width: 460,
          height: 460,
          borderRadius: "50%",
          background: "radial-gradient(circle, #1a2a4a20 0%, transparent 70%)",
          filter: "blur(90px)",
          pointerEvents: "none",
        }}
      />

      {/* ═══════ 顶部标签行（固定） ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 70,
          left: 64,
          right: 64,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div
          style={{
            fontSize: 22,
            color: "rgba(255,255,255,0.42)",
            border: "1px solid rgba(255,255,255,0.12)",
            padding: "8px 18px",
            borderRadius: 24,
            letterSpacing: 1,
          }}
        >
          个人观点 · 仅供参考
        </div>
        <div style={{ display: "flex", gap: 12 }}>
          {["认知觉醒", "提升自己", "思维模式"].map((tag) => (
            <span
              key={tag}
              style={{
                fontSize: 20,
                color: "rgba(255,255,255,0.5)",
                border: "1px solid rgba(79,140,255,0.22)",
                padding: "7px 16px",
                borderRadius: 22,
                letterSpacing: 0.5,
              }}
            >
              {tag}
            </span>
          ))}
        </div>
      </div>

      {/* ═══════ 头像区域 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 250,
          left: "50%",
          transform: "translateX(-50%)",
          width: 360,
          height: 360,
          borderRadius: "50%",
          overflow: "hidden",
          boxShadow: `
            0 0 0 3px rgba(79,140,255,0.35),
            0 0 56px ${accent}28,
            0 12px 44px rgba(0,0,0,0.55)
          `,
        }}
      >
        <Img
          src={staticFile(avatar)}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </div>

      {/* 头像外圈呼吸光环 */}
      <div
        style={{
          position: "absolute",
          top: 236,
          left: "50%",
          transform: "translateX(-50%)",
          width: 388,
          height: 388,
          borderRadius: "50%",
          border: `1.5px solid ${accent}30`,
          boxShadow: `0 0 36px ${accent}18`,
          pointerEvents: "none",
        }}
      />

      {/* ═══════ 频道名 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 660,
          left: 0,
          right: 0,
          textAlign: "center",
          fontSize: 38,
          fontWeight: 500,
          color: "rgba(255,255,255,0.78)",
          letterSpacing: 8,
        }}
      >
        {channelName}
      </div>

      {/* ═══════ 分隔装饰 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 728,
          left: "50%",
          transform: "translateX(-50%)",
          display: "flex",
          alignItems: "center",
          gap: 14,
        }}
      >
        <div style={{ width: 40, height: 1.5, background: `${accent}60`, borderRadius: 1 }} />
        <div
          style={{
            width: 9,
            height: 9,
            borderRadius: "50%",
            background: accent,
            boxShadow: `0 0 10px ${accent}80`,
          }}
        />
        <div style={{ width: 40, height: 1.5, background: `${accent}60`, borderRadius: 1 }} />
      </div>

      {/* ═══════ 主标题区：vol.X + 标题 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 780,
          left: 80,
          right: 80,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 20,
        }}
      >
        {/* 期数（单独一行） */}
        <span
          style={{
            fontSize: 54,
            fontWeight: 800,
            color: accent,
            fontFamily: "'Kaiti SC','STKaiti','Songti SC','SimSun',serif",
            letterSpacing: 2,
            textShadow: `0 0 24px ${accent}35`,
            whiteSpace: "nowrap",
          }}
        >
          {volPrefix}{episodeNumber}
        </span>
        {/* 标题（支持高亮，限宽分行，不撑满整行） */}
        <div
          style={{
            maxWidth: 700,
            fontSize: 48,
            fontWeight: 700,
            color: "#fff",
            lineHeight: 1.5,
            letterSpacing: 2,
            textShadow: "0 2px 24px rgba(0,0,0,0.5)",
            textAlign: "center",
          }}
        >
          {parts.map((seg, i) =>
            seg.highlight ? (
              <span key={i} style={{ color: accent }}>
                {seg.text}
              </span>
            ) : (
              <span key={i}>{seg.text}</span>
            )
          )}
        </div>
      </div>

      {/* ═══════ 标语（去掉"每周一期"字眼，保留其余） ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 1180,
          left: 0,
          right: 0,
          textAlign: "center",
          fontSize: 28,
          fontWeight: 400,
          color: accent,
          letterSpacing: 6,
          opacity: 0.85,
        }}
      >
        陪你慢慢变好
      </div>

      {/* ═══════ 中部装饰波形 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 1320,
          left: 90,
          right: 90,
          height: 64,
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "center",
          gap: 4,
          opacity: 0.4,
        }}
      >
        {Array.from({ length: 64 }, (_, i) => {
          const center = 31.5;
          const dist = Math.abs(i - center) / center;
          const env = 0.25 + 0.75 * Math.exp(-dist * dist * 2.4);
          const h = 6 + 52 * env * (0.4 + 0.6 * Math.abs(Math.sin(i * 0.5)));
          return (
            <div
              key={i}
              style={{
                width: i === Math.floor(center) || i === Math.ceil(center) ? 4 : 2,
                height: h,
                borderRadius: 1,
                background:
                  i === Math.floor(center) || i === Math.ceil(center)
                    ? accent
                    : "rgba(255,255,255,0.85)",
              }}
            />
          );
        })}
      </div>

      {/* ═══════ 底部引导 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 1480,
          left: 0,
          right: 0,
          textAlign: "center",
          fontSize: 24,
          color: "rgba(255,255,255,0.5)",
          letterSpacing: 3,
        }}
      >
        点击收听本期深度对谈
      </div>

      {/* ═══════ 底部装饰线 ═══════ */}
      <div
        style={{
          position: "absolute",
          bottom: 120,
          left: 64,
          right: 64,
          height: 1,
          background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.12), transparent)",
        }}
      />

      {/* ═══════ 底部小标（去掉"扫码订阅"字眼，保留其余） ═══════ */}
      <div
        style={{
          position: "absolute",
          bottom: 56,
          left: 0,
          right: 0,
          textAlign: "center",
          fontSize: 20,
          color: "rgba(255,255,255,0.32)",
          letterSpacing: 2,
        }}
      >
        不错过每一次成长
      </div>
    </AbsoluteFill>
  );
};
