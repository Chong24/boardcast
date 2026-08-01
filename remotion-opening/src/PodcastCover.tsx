import React from "react";
import {
  AbsoluteFill,
  useCurrentFrame,
  staticFile,
  Img,
  useVideoConfig,
} from "remotion";

// ═══════════════════════════════════════════════════════════════
//  PodcastCover — 封面模板（纯代码生成，零图片依赖）
//
//  背景：深色基底 + 左侧视觉装饰区（纯 CSS 绘制，模拟原参考图插画区视觉重量）
//  每期只改文字：标题 / 副标题 / 高亮词 / 期数 / 公式列表 / 收获列表 / 钩子标签
//
//  支持多比例输出：16:9(1920×1080) / 4:3(1440×1080) / 3:4(1080×1440)
// ═══════════════════════════════════════════════════════════════

const BASE_W = 1920;
const BASE_H = 1080;

export interface FormulaItem {
  /** 公式名称，如 "贝叶斯公式" */
  name: string;
  /** 一行简短说明，如 "用概率和证据，做更聪明的判断" */
  desc: string;
}

export interface BenefitItem {
  /** 收获标题，如 "一套通用的方法论" */
  title: string;
  /** 收获说明，如 "适用于学习、工作与生活" */
  desc: string;
}

export interface PodcastCoverProps {
  /** 期数 → vol.N */
  episodeNumber: number;
  /** 本期主标题，如 "一套小白终身可用的方法论" */
  episodeTitle: string;
  /** 标题中需高亮的词（蓝色强调），如 ["小白"] */
  titleHighlight?: string[];
  /** 左上角钩子标签（黄底），如 "小白也能用" */
  hookTag?: string;
  /** 主标题下方的副标题（黄色刷子背景），如 "从思考到决策，让你更清醒、更高效" */
  subtitle?: string;
  /** 左侧面板标题（蓝刷），如 "3大底层思维工具" */
  sectionLeftTitle?: string;
  /** 左侧公式卡片列表（默认 3 条） */
  formulas?: FormulaItem[];
  /** 右侧面板标题（黄刷），如 "本期你将获得" */
  sectionRightTitle?: string;
  /** 右侧收获列表（默认 3 条） */
  benefits?: BenefitItem[];
}

/** 默认第二期的完整内容（作为 Composition defaultProps 的示例） */
export const DEFAULT_EP2_COVER: PodcastCoverProps = {
  episodeNumber: 2,
  episodeTitle: "一套小白终身可用的方法论",
  titleHighlight: ["小白"],
  hookTag: "小白也能用",
  subtitle: "从思考到决策，让你更清醒、更高效",
  sectionLeftTitle: "3大底层思维工具",
  formulas: [
    { name: "贝叶斯公式", desc: "用概率和证据，做更聪明的判断" },
    { name: "奥卡姆剃刀", desc: "用最简单的解释，找到真相" },
    { name: "第一性原理", desc: "回归本质，从0到1解决问题" },
  ],
  sectionRightTitle: "本期你将获得",
  benefits: [
    { title: "一套通用的方法论", desc: "适用于学习、工作与生活" },
    { title: "摆脱盲目决策", desc: "让每一步更有依据" },
    { title: "提升思考效率", desc: "用系统方法解决复杂问题" },
  ],
};

export const PodcastCover: React.FC<PodcastCoverProps> = ({
  episodeNumber,
  episodeTitle,
  titleHighlight = [],
  hookTag = "",
  subtitle = "",
  sectionLeftTitle = "",
  formulas = [],
  sectionRightTitle = "",
  benefits = [],
}) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const scaleX = width / BASE_W;
  const scaleY = height / BASE_H;
  const s = Math.min(scaleX, scaleY);
  const px = (v: number) => v * s;

  // 轻微呼吸动画
  const breathe = 1 + Math.sin(frame * 0.04) * 0.006;

  // ─── 标题高亮渲染 ───
  const renderHighlighted = (text: string) => {
    if (!titleHighlight.length) return <span style={{ color: "#fff" }}>{text}</span>;
    const parts: React.ReactNode[] = [];
    let remaining = text;
    for (const hw of titleHighlight) {
      const idx = remaining.indexOf(hw);
      if (idx === -1) continue;
      if (idx > 0) parts.push(<span key={`p-${parts.length}`}>{remaining.slice(0, idx)}</span>);
      parts.push(
        <span key={`h-${parts.length}`} style={{ color: "#4f8cff", fontWeight: 950 }}>
          {hw}
        </span>
      );
      remaining = remaining.slice(idx + hw.length);
    }
    if (remaining) parts.push(<span key={`p-${parts.length}`}>{remaining}</span>);
    return <>{parts}</>;
  };

  // 公式卡片图标（纯 CSS 绘制，无需图片）
  const formulaIcons = [
    // 大脑（贝叶斯）
    <svg key="brain" viewBox="0 0 48 48" fill="none" style={{ width: px(52), height: px(52) }}>
      <circle cx="24" cy="22" r="18" stroke="#4f8cff" strokeWidth="2.5" fill="none"/>
      <path d="M16 18 Q24 10 32 18" stroke="#4f8cff" strokeWidth="2" fill="none"/>
      <path d="M14 26 Q24 34 34 26" stroke="#4f8cff" strokeWidth="2" fill="none"/>
      <circle cx="18" cy="20" r="2" fill="#4f8cff"/><circle cx="30" cy="20" r="2" fill="#4f8cff"/>
      <line x1="24" y1="22" x2="24" y2="30" stroke="#4f8cff" strokeWidth="2"/>
    </svg>,
    // 剃刀/笔（奥卡姆）
    <svg key="knife" viewBox="0 0 48 48" fill="none" style={{ width: px(52), height: px(52) }}>
      <path d="M12 36 L28 14 L33 17 L17 39 Z" stroke="#34c759" strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
      <path d="M10 38 L14 34" stroke="#34c759" strokeWidth="2.5" strokeLinecap="round"/>
      <line x1="29" y1="13" x2="35" y2="11" stroke="#34c759" strokeWidth="2" strokeLinecap="round"/>
    </svg>,
    // 立方体（第一性原理）
    <svg key="cube" viewBox="0 0 48 48" fill="none" style={{ width: px(52), height: px(52) }}>
      <path d="M24 6 L40 15 L24 24 L8 15 Z" stroke="#4f8cff" strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
      <path d="M8 15 L24 24 L24 40" stroke="#4f8cff" strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
      <path d="M40 15 L24 24 L24 40" stroke="#4f8cff" strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
    </svg>,
  ];

  return (
    <AbsoluteFill style={{ backgroundColor: "#0a0e1a", transform: `scale(${breathe})` }}>

      {/* ═══ 纯代码绘制背景（不依赖任何外部图片） ═══ */}
      {/* 深色基底 + 左侧视觉装饰区，模拟原参考图宇航员插画的视觉重量 */}
      <AbsoluteFill
        style={{
          backgroundColor: "#0a0e1a",
          backgroundImage:
            "radial-gradient(120% 120% at 18% 28%, rgba(79,140,255,0.16) 0%, rgba(10,14,26,0.85) 52%, #060a16 100%)",
        }}
      />
      {/* 左侧柔光晕（代表品牌插画区，纯 CSS 绘制，无图片依赖） */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: width * 0.46,
          height: height,
          background:
            "radial-gradient(58% 58% at 30% 46%, rgba(79,140,255,0.13) 0%, rgba(37,99,235,0.05) 42%, transparent 72%)",
          pointerEvents: "none",
        }}
      />

      {/* ═══ 半透明遮罩（底部区域加深，确保下方文字可读） ═══ */}
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: "42%",
          background:
            "linear-gradient(to bottom, rgba(6,10,22,0.45) 0%, rgba(6,10,22,0.88) 100%)",
        }}
      />

      {/* ════════════ 顶部文字区（在底图上方） ════════════ */}

      {/* 左上角钩子标签（黄底黑字，微倾斜） */}
      {hookTag && (
        <div
          style={{
            position: "absolute",
            top: px(26),
            left: px(32),
            background: "#FFD54F",
            color: "#000",
            fontSize: px(22),
            fontWeight: 800,
            padding: `${px(5)} ${px(18)} ${px(5)} ${px(14)}`,
            borderRadius: px(4),
            transform: "rotate(-2deg)",
            letterSpacing: px(1),
          }}
        >
          {hookTag}
        </div>
      )}

      {/* 主标题（超大粗体，白色+蓝色高亮） */}
      <div
        style={{
          position: "absolute",
          top: px(64),
          left: px(32),
          right: px(180),
          fontSize: px(76),
          fontWeight: 950,
          lineHeight: 1.08,
          letterSpacing: px(2),
          color: "#fff",
          fontStyle: "italic",
          textShadow:
            "0 2px 0 rgba(0,0,0,0.35), 0 4px 20px rgba(0,0,0,0.5)",
        }}
      >
        {renderHighlighted(episodeTitle)}
      </div>

      {/* 副标题（黄色刷子背景条） */}
      {subtitle && (
        <div
          style={{
            position: "absolute",
            top: px(172),
            left: px(32),
            right: px(200),
            background: "rgba(255,213,79,0.92)",
            color: "#000",
            fontSize: px(24),
            fontWeight: 700,
            padding: `${px(7)} ${px(20)}`,
            borderRadius: px(4),
            display: "inline-block",
            letterSpacing: px(2),
            transform: "rotate(-0.5deg)",
          }}
        >
          {subtitle}
        </div>
      )}

      {/* vol.N 徽章（右上角蓝色圆角） */}
      <div
        style={{
          position: "absolute",
          top: px(56),
          right: px(36),
          background: "#2563eb",
          color: "#fff",
          fontSize: px(32),
          fontWeight: 900,
          padding: `${px(6)} ${px(20)}`,
          borderRadius: px(10),
          letterSpacing: px(1),
          boxShadow: "0 3px 12px rgba(37,99,235,0.4)",
        }}
      >
        vol.{episodeNumber}
      </div>

      {/* ════════════ 底部双栏区（左：公式 / 右：收获） ════════════ */}

      {/* 左侧面板：公式列表 */}
      <div
        style={{
          position: "absolute",
          bottom: px(44),
          left: px(32),
          width: px(880),
        }}
      >
        {/* 左面板标题（蓝刷风格） */}
        {sectionLeftTitle && (
          <div
            style={{
              display: "inline-block",
              background: "#1d4ed8",
              color: "#fff",
              fontSize: px(28),
              fontWeight: 900,
              padding: `${px(6)} ${px(22)}`,
              borderRadius: px(6),
              marginBottom: px(12),
              letterSpacing: px(2),
            }}
          >
            {sectionLeftTitle}
          </div>
        )}

        {/* 公式卡片列表 */}
        <div style={{ display: "flex", flexDirection: "column", gap: px(10) }}>
          {(formulas.length > 0 ? formulas : [{ name: "", desc: "" }]).map((item, i) => (
            <div
              key={i}
              style={{
                display: "flex",
                alignItems: "center",
                gap: px(14),
                background: "rgba(255,255,255,0.06)",
                border: `${px(1.5)} solid rgba(79,140,255,0.35)`,
                borderRadius: px(12),
                padding: `${px(12)} ${px(18)}`,
              }}
            >
              {/* 图标 */}
              <div style={{ flexShrink: 0, display: "flex", alignItems: "center", justifyContent: "center" }}>
                {formulaIcons[i % formulaIcons.length]}
              </div>
              {/* 名称 + 说明 */}
              <div>
                <div style={{ fontSize: px(22), fontWeight: 800, color: "#fff", lineHeight: 1.25 }}>
                  {item.name || "—"}
                </div>
                {item.desc && (
                  <div style={{ fontSize: px(14), color: "rgba(255,255,255,0.55)", marginTop: px(2) }}>
                    {item.desc}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 右侧面板：收获列表 */}
      <div
        style={{
          position: "absolute",
          bottom: px(44),
          right: px(32),
          width: px(900),
        }}
      >
        {/* 右面板标题（黄刷风格） */}
        {sectionRightTitle && (
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: px(8),
              background: "rgba(255,213,79,0.92)",
              color: "#000",
              fontSize: px(26),
              fontWeight: 900,
              padding: `${px(6)} ${px(20)}`,
              borderRadius: px(6),
              marginBottom: px(12),
              letterSpacing: px(2),
            }}
          >
            {sectionRightTitle}
            <span style={{ fontSize: px(18) }}>↻</span>
          </div>
        )}

        {/* 收益卡片（黄色边框容器） */}
        <div
          style={{
            background: "rgba(255,213,79,0.06)",
            border: `${px(2)} solid rgba(255,213,79,0.45)`,
            borderRadius: px(14),
            padding: px(16),
          }}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: px(10) }}>
            {(benefits.length > 0 ? benefits : [{ title: "", desc: "" }]).map((item, i) => (
              <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: px(12) }}>
                {/* ✓ 勾选圆圈 */}
                <div
                  style={{
                    flexShrink: 0,
                    width: px(28),
                    height: px(28),
                    borderRadius: "50%",
                    border: `${px(2.5)} solid #4f8cff`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    marginTop: px(2),
                  }}
                >
                  <span style={{ color: "#4f8cff", fontSize: px(16), fontWeight: 900 }}>✓</span>
                </div>
                <div>
                  <div style={{ fontSize: px(20), fontWeight: 700, color: "#fff", lineHeight: 1.3 }}>
                    {item.title || "—"}
                  </div>
                  {item.desc && (
                    <div style={{ fontSize: px(14), color: "rgba(255,255,255,0.5)", marginTop: px(2) }}>
                      {item.desc}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

    </AbsoluteFill>
  );
};
