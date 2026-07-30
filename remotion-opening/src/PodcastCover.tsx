import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";

/* ─────────────── 播客通用封面模板 ───────────────
 *
 * 1080 × 1080 正方形封面，与 BroadcastLandscape 视频风格统一。
 * 只有两处动态内容（每期不同）：
 *   • episodeNumber  — 期数（如 1 → vol.1）
 *   • episodeTitle   — 本集标题
 *   • titleHighlight — 标题中需要高亮的词（可选）
 *
 * 其余全部固定：频道名 / 头像 / accent 色 / 标签 / 装饰。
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
  const SIZE = 1080;

  // 高亮渲染：把标题拆成片段，匹配到的词用 accent 色
  const highlightSet = new Set(titleHighlight.map((w) => w.toLowerCase()));
  const parts = React.useMemo(() => {
    if (!titleHighlight.length || !episodeTitle) return [episodeTitle];
    // 按 highlight 词拆分（简单版：逐个高亮词做正则分割）
    let text = episodeTitle;
    const segments: { text: string; highlight: boolean }[] = [];
    // 构建正则：按高亮词优先最长匹配排序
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
        width: SIZE,
        height: SIZE,
        background: `linear-gradient(145deg, #0a0c14 0%, #0d1224 40%, #111827 100%)`,
        fontFamily:
          "'PingFang SC', 'Microsoft YaHei', 'Noto Sans SC', sans-serif",
        overflow: "hidden",
        position: "relative",
      }}
    >
      {/* ═══════ 背景光晕层 ═══════ */}
      {/* 中央主光晕 */}
      <div
        style={{
          position: "absolute",
          top: "18%",
          left: "50%",
          transform: "translateX(-50%)",
          width: 520,
          height: 520,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accent}18 0%, transparent 70%)`,
          filter: "blur(60px)",
          pointerEvents: "none",
        }}
      />
      {/* 底部辅助光晕 */}
      <div
        style={{
          position: "absolute",
          bottom: "-10%",
          right: "-5%",
          width: 400,
          height: 400,
          borderRadius: "50%",
          background: "radial-gradient(circle, #1a2a4a20 0%, transparent 70%)",
          filter: "blur(80px)",
          pointerEvents: "none",
        }}
      />

      {/* ═══════ 顶部装饰线 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 52,
          left: 60,
          right: 60,
          height: 1,
          background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.12), transparent)",
        }}
      />

      {/* ═══════ 头像区域 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 90,
          left: "50%",
          transform: "translateX(-50%)",
          width: 280,
          height: 280,
          borderRadius: "50%",
          overflow: "hidden",
          boxShadow: `
            0 0 0 3px rgba(79,140,255,0.35),
            0 0 40px ${accent}25,
            0 8px 32px rgba(0,0,0,0.5)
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
          top: 82,
          left: "50%",
          transform: "translateX(-50%)",
          width: 296,
          height: 296,
          borderRadius: "50%",
          border: `1.5px solid ${accent}30`,
          boxShadow: `0 0 30px ${accent}15`,
          pointerEvents: "none",
        }}
      />

      {/* ═══════ 频道名 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 386,
          left: 0,
          right: 0,
          textAlign: "center",
          fontSize: 32,
          fontWeight: 500,
          color: "rgba(255,255,255,0.75)",
          letterSpacing: 6,
        }}
      >
        {channelName}
      </div>

      {/* ═══════ 分隔装饰 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 436,
          left: "50%",
          transform: "translateX(-50%)",
          display: "flex",
          alignItems: "center",
          gap: 12,
        }}
      >
        <div style={{ width: 32, height: 1.5, background: `${accent}60`, borderRadius: 1 }} />
        <div
          style={{
            width: 7,
            height: 7,
            borderRadius: "50%",
            background: accent,
            boxShadow: `0 0 8px ${accent}80`,
          }}
        />
        <div style={{ width: 32, height: 1.5, background: `${accent}60`, borderRadius: 1 }} />
      </div>

      {/* ═══════ 主标题区：vol.X + 标题 ═══════ */}
      <div
        style={{
          position: "absolute",
          top: 468,
          left: 0,
          right: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 16,
          paddingHorizontal: 70,
        }}
      >
        {/* 期数 + 标题一行 */}
        <div
          style={{
            display: "flex",
            alignItems: "baseline",
            justifyContent: "center",
            gap: 16,
            flexWrap: "wrap",
          }}
        >
          {/* vol.X */}
          <span
            style={{
              fontSize: 42,
              fontWeight: 800,
              color: accent,
              fontFamily: "'Kaiti SC','STKaiti','Songti SC','SimSun',serif",
              letterSpacing: 2,
              textShadow: `0 0 20px ${accent}30`,
              whiteSpace: "nowrap",
            }}
          >
            {volPrefix}{episodeNumber}
          </span>
          <span
            style={{
              fontSize: 16,
              color: "rgba(255,255,255,0.35)",
              fontWeight: 300,
            }}
          >
            |
          </span>
          {/* 标题（支持高亮） */}
          <span
            style={{
              fontSize: 48,
              fontWeight: 700,
              color: "#fff",
              lineHeight: 1.25,
              letterSpacing: 2,
              textShadow: "0 2px 20px rgba(0,0,0,0.5)",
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
          </span>
        </div>
      </div>

      {/* ═══════ 底部标签栏 ═══════ */}
      <div
        style={{
          position: "absolute",
          bottom: 56,
          left: 60,
          right: 60,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        {/* 左标签 */}
        <div
          style={{
            fontSize: 14,
            color: "rgba(255,255,255,0.4)",
            border: "1px solid rgba(255,255,255,0.12)",
            padding: "6px 14px",
            borderRadius: 20,
            letterSpacing: 1,
          }}
        >
          个人观点 · 仅供参考
        </div>

        {/* 右侧标签组 */}
        <div style={{ display: "flex", gap: 10 }}>
          {["认知觉醒", "提升自己", "思维模式"].map((tag) => (
            <span
              key={tag}
              style={{
                fontSize: 13,
                color: "rgba(255,255,255,0.45)",
                border: "1px solid rgba(79,140,255,0.2)",
                padding: "5px 12px",
                borderRadius: 20,
                letterSpacing: 0.5,
              }}
            >
              {tag}
            </span>
          ))}
        </div>
      </div>

      {/* ═══════ 底部装饰波形 ═══════ */}
      <div
        style={{
          position: "absolute",
          bottom: 28,
          left: 60,
          right: 60,
          height: 28,
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "center",
          gap: 2.5,
          opacity: 0.35,
        }}
        >
          {Array.from({ length: 50 }, (_, i) => {
            const center = 24.5;
            const dist = Math.abs(i - center) / center;
            const env = 0.3 + 0.7 * Math.exp(-dist * dist * 3);
            const h = 4 + 20 * env * (0.4 + 0.6 * Math.abs(Math.sin(i * 0.55)));
            return (
              <div
                key={i}
                style={{
                  width: i === Math.floor(center) || i === Math.ceil(center) ? 3 : 1.5,
                  height: h,
                  borderRadius: 1,
                  background: i === Math.floor(center) || i === Math.ceil(center)
                    ? accent
                    : "rgba(255,255,255,0.85)",
                }}
              />
            );
          })}
        </div>
    </AbsoluteFill>
  );
};
