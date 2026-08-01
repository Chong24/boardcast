"""第二期播客视频 + 封面生成驱动（标题：一套小白终身可用的方法论）。

复用现有 landscape_renderer / tts_engine：
  - 把博客体文稿切成字幕行（单男声叙述）
  - 渲染 PodcastCover 竖屏封面（vol.2）
  - synthesize 出主音频 + 字幕段
  - render_broadcast_landscape 出横屏成片
"""
import os
import json
import re
import uuid

from services.landscape_renderer import render_podcast_cover, render_broadcast_landscape
from services.tts_engine import synthesize
from config import OUTPUT_DIR

TOPIC = "一套小白终身可用的方法论"
EPISODE = 2
TASK_ID = f"ep2_{uuid.uuid4().hex[:8]}"
TASK_DIR = os.path.join(OUTPUT_DIR, TASK_ID)
os.makedirs(TASK_DIR, exist_ok=True)


def _load_script_lines():
    """读取博客体文稿，剥离全部 markdown 语法，只留纯叙述文字（避免 TTS 读出星号）。"""
    md_path = "/Users/wang/Documents/POC/broadcast/博客文稿_取景框方法论.md"
    with open(md_path, "r", encoding="utf-8") as f:
        raw = f.read()

    lines = []
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        # 丢弃 blockquote 引言 / 分隔线（纯 - 行）的标记，但保留文字内容
        if s.startswith(">"):
            continue
        if set(s) <= set("-"):
            continue
        # 去掉 markdown 标题 # / ## 前缀，保留标题文字
        if s.startswith("#"):
            s = s.lstrip("#").strip()
            if not s:
                continue
        # ── 新增：剥离 markdown 加粗 / 斜体 / 行内代码 / 链接，仅留纯文字 ──
        s = re.sub(r"\*\*(.*?)\*\*", r"\1", s)        # **粗体** → 粗体
        s = re.sub(r"\*(.*?)\*", r"\1", s)            # *斜体* → 斜体
        s = re.sub(r"`(.*?)`", r"\1", s)              # `代码` → 代码
        s = re.sub(r"\[(.*?)\]\([^)]*\)", r"\1", s)  # [文字](链接) → 文字
        s = re.sub(r"<(.*?)>", r"\1", s)              # <文字> → 文字（兼容少数写法）
        if s.strip():
            lines.append(s)
    return lines


def _split_subtitle_chunks(lines, cap=33):
    """仿前端 splitScript：按句末标点切，超长再按逗号切。"""
    out = []
    for para in lines:
        parts = re.split(r"(?<=[。！？])|(?<=[.!?])", para)
        buf = []
        for p in parts:
            if not p.strip():
                continue
            buf.append(p)
            joined = "".join(buf)
            if len(joined) > cap:
                out.append(joined)
                buf = []
        if buf:
            out.append("".join(buf))
    final = []
    for chunk in out:
        if len(chunk) <= cap:
            final.append(chunk)
            continue
        sub = re.split(r"(?<=、)|(?<=，)|(?<=,)", chunk)
        cur = ""
        for s in sub:
            cur += s
            if len(cur) > cap:
                final.append(cur)
                cur = ""
        if cur:
            final.append(cur)
    return [c for c in final if c.strip()]


def main():
    lines = _load_script_lines()
    chunks = _split_subtitle_chunks(lines)
    script_data = [{"speaker": "A", "text": c} for c in chunks]

    # 1. 封面（vol.2，完整字段）
    cover_paths = render_podcast_cover(
        topic=TOPIC,
        episode_number=EPISODE,
        title_highlight=["小白"],
        output_dir=TASK_DIR,
        hook_tag="小白也能用",
        subtitle="从思考到决策，让你更清醒、更高效",
        section_left_title="3大底层思维工具",
        formulas=[
            {"name": "贝叶斯公式", "desc": "用概率和证据，做更聪明的判断"},
            {"name": "奥卡姆剃刀", "desc": "用最简单的解释，找到真相"},
            {"name": "第一性原理", "desc": "回归本质，从0到1解决问题"},
        ],
        section_right_title="本期你将获得",
        benefits=[
            {"title": "一套通用的方法论", "desc": "适用于学习、工作与生活"},
            {"title": "摆脱盲目决策", "desc": "让每一步更有依据"},
            {"title": "提升思考效率", "desc": "用系统方法解决复杂问题"},
        ],
    )

    # 2. 合成主音频 + 字幕段
    _, _, segments = synthesize(script_data, TASK_DIR)

    # 3. 横屏成片
    video_path = render_broadcast_landscape(
        topic=TOPIC,
        segments=segments,
        audio_path=os.path.join(TASK_DIR, "audio.mp3"),
        task_dir=TASK_DIR,
        task_id=TASK_ID,
        episode_number=EPISODE,
        title_highlight=["小白"],
    )

    # 4. 存任务元信息
    with open(os.path.join(TASK_DIR, "info.json"), "w", encoding="utf-8") as f:
        json.dump({"topic": TOPIC, "episode_number": EPISODE}, f, ensure_ascii=False)
    with open(os.path.join(TASK_DIR, "segments.json"), "w", encoding="utf-8") as f:
        json.dump(segments, f, ensure_ascii=False)
    with open(os.path.join(TASK_DIR, "script.json"), "w", encoding="utf-8") as f:
        json.dump(script_data, f, ensure_ascii=False)

    print(f"[ok] 任务目录: {TASK_DIR}")
    for cp in (cover_paths or []):
        print(f"[ok] 封面: {cp}")
    print(f"[ok] 视频: {video_path}")
    print(f"[ok] 字幕段数: {len(segments)}")


if __name__ == "__main__":
    main()
