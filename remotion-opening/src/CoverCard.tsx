import React from "react";

export type CoverCardProps = {
  title: string;
  subtitle: string;
  emoji: string;
  from: string;
  to: string;
  selected?: boolean;
  /** 选中发光环进度 0..1（仅 selected 时使用） */
  ring?: number;
  /** 卡片像素尺寸 */
  size?: number;
};

/**
 * 单张封面卡片的纯视觉渲染（不含定位）。
 * 渐变底 + emoji + 主标题（自动换行）+ 副标题 + 选中发光环。
 */
export const CoverCard: React.FC<CoverCardProps> = ({
  title,
  subtitle,
  emoji,
  from,
  to,
  selected = false,
  ring = 0,
  size = 360,
}) => {
  const w = size;
  const h = size * 4 / 3; // 3:4 竖向卡
  return (
    <div
      style={{
        position: "relative",
        width: w,
        height: h,
        borderRadius: 28,
        overflow: "hidden",
        background: `linear-gradient(160deg, ${from} 0%, ${to} 100%)`,
        boxShadow: selected
          ? "0 30px 60px rgba(0,0,0,0.45)"
          : "0 16px 32px rgba(0,0,0,0.35)",
        border: "1px solid rgba(255,255,255,0.18)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        color: "white",
        fontFamily:
          "'PingFang SC','Microsoft YaHei','Hiragino Sans GB',sans-serif",
      }}
    >
      {/* 顶部高光 */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: "40%",
          background:
            "linear-gradient(180deg, rgba(255,255,255,0.22), rgba(255,255,255,0))",
        }}
      />
      <div style={{ fontSize: 96, lineHeight: 1, marginBottom: 26 }}>
        {emoji}
      </div>
      <div
        style={{
          fontSize: 30,
          fontWeight: 800,
          textAlign: "center",
          lineHeight: 1.28,
          padding: "0 26px",
          textShadow: "0 2px 6px rgba(0,0,0,0.35)",
        }}
      >
        {title}
      </div>
      <div
        style={{
          marginTop: 16,
          fontSize: 18,
          fontWeight: 500,
          opacity: 0.85,
          textAlign: "center",
          padding: "0 26px",
        }}
      >
        {subtitle}
      </div>

      {/* 选中发光环 */}
      {selected && (
        <div
          style={{
            position: "absolute",
            inset: -8,
            borderRadius: 34,
            border: "3px solid rgba(255,255,255,0.95)",
            boxShadow:
              "0 0 0 4px rgba(255,255,255,0.25), 0 0 36px 6px rgba(255,255,255,0.55)",
            transform: `scale(${1 + (1 - ring) * 0.18})`,
            opacity: ring,
            pointerEvents: "none",
          }}
        />
      )}
    </div>
  );
};
