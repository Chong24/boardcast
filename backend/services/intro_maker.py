"""开头动画生成模块：已迁移到 Remotion 渲染。

保留旧的 PIL 辅助函数作为参考/回退，实际 generate_intro_video 现在调用
Remotion 项目 remotion-opening/ 渲染固定开场动画（卡片横移 + 选中放大 +
TTS 语音 + 音效），并拼接到主视频前。
"""
import base64
import json
import math
import os
import random
import subprocess
import sys
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import VIDEO_WIDTH, VIDEO_HEIGHT
from services.cover_maker import (
    _draw_gradient,
    TEMPLATES,
    _resolve_font,
    _wrap_text,
)

INTRO_FPS = 30
INTRO_TARGET_DURATION = 8.0  # Remotion 开场固定 8s

REMOTION_ROOT = "/Users/wang/Documents/POC/broadcast/remotion-opening"
NODE_BIN = "/Users/wang/.workbuddy/binaries/node/versions/22.22.2/bin"
OPENING_SFX = os.path.join(REMOTION_ROOT, "public", "sfx", "opening_bg.mp3")

CARD_W = 280
CARD_H = 380
CARD_RADIUS = 24
SLIDE_SPACING = CARD_W + 80

CARD_COLOR_SCHEMES = [
    {"emoji": "📚", "start": (255, 170, 130), "end": (255, 120, 90)},
    {"emoji": "💡", "start": (90, 190, 255), "end": (50, 130, 250)},
    {"emoji": "🤖", "start": (170, 130, 210), "end": (250, 150, 190)},
    {"emoji": "🧠", "start": (90, 220, 170), "end": (70, 190, 150)},
    {"emoji": "🔥", "start": (255, 130, 90), "end": (255, 70, 70)},
    {"emoji": "💼", "start": (130, 170, 250), "end": (90, 120, 210)},
    {"emoji": "🌱", "start": (150, 210, 130), "end": (90, 170, 110)},
    {"emoji": "🎯", "start": (250, 190, 90), "end": (250, 140, 50)},
    {"emoji": "💬", "start": (190, 150, 250), "end": (140, 90, 210)},
    {"emoji": "✨", "start": (90, 200, 250), "end": (70, 150, 220)},
    {"emoji": "🎬", "start": (250, 120, 150), "end": (220, 80, 120)},
    {"emoji": "🚀", "start": (100, 180, 250), "end": (80, 120, 200)},
]

SLIDE_TOPICS = [
    ("AI时代如何不被淘汰", "普通人的生存指南"),
    ("年轻人的消费降级", "省钱还是赚更多"),
    ("35岁职场危机真相", "中年困境怎么破"),
    ("副业赚钱靠谱吗", "搞钱路子大盘点"),
    ("远程办公是趋势吗", "自由还是内卷"),
    ("内卷破局之道", "跳出死循环"),
    ("社交恐惧怎么办", "i人自救指南"),
    ("数字游民真实生活", "边玩边赚靠谱吗"),
    ("当代年轻人的焦虑", "压力来源在哪"),
    ("房价到底怎么了", "现在该上车吗"),
    ("躺平还是奋斗", "年轻人的选择"),
    ("情绪价值是什么", "为什么这么重要"),
]


def _find_exec(name: str) -> str:
    for candidate in [f"/opt/homebrew/bin/{name}", name]:
        try:
            subprocess.run([candidate, "-version"], capture_output=True, check=True)
            return candidate
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    raise RuntimeError(f"未找到 {name}")


def _get_audio_duration(audio_path: str) -> float:
    ffprobe = _find_exec("ffprobe")
    import json
    result = subprocess.run(
        [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", audio_path],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def _ease_out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


def _ease_in_out_cubic(t: float) -> float:
    if t < 0.5:
        return 4 * t * t * t
    return 1 - ((-2 * t + 2) ** 3) / 2


def _ease_out_back(t: float) -> float:
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def _draw_vertical_gradient(img: Image.Image, start_color: tuple, end_color: tuple) -> None:
    width, height = img.size
    draw = ImageDraw.Draw(img)
    for y in range(height):
        ratio = y / max(1, height - 1)
        r = int(start_color[0] + (end_color[0] - start_color[0]) * ratio)
        g = int(start_color[1] + (end_color[1] - start_color[1]) * ratio)
        b = int(start_color[2] + (end_color[2] - start_color[2]) * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))


def _get_topic_subtitle(topic: str) -> str:
    for title, sub in SLIDE_TOPICS:
        if title == topic:
            return sub
    return "值得讨论的话题"


def _render_card(
    w: int,
    h: int,
    radius: int,
    topic: str,
    subtitle: str,
    emoji: str,
    start_c: tuple,
    end_c: tuple,
    title_size: int,
    subtitle_size: int,
    emoji_size: int,
) -> Image.Image:
    padding = 28
    shadow_offset = 8
    shadow_blur = 14

    canvas_w = w + shadow_offset * 2 + shadow_blur * 2
    canvas_h = h + shadow_offset * 2 + shadow_blur * 2
    card = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    shadow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sx = shadow_blur
    sy = shadow_blur
    sdraw.rounded_rectangle(
        [(sx, sy + shadow_offset // 2), (sx + w, sy + h + shadow_offset // 2)],
        radius=radius,
        fill=(0, 0, 0, 60),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=shadow_blur // 2))
    card = Image.alpha_composite(card, shadow)

    body = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    _draw_vertical_gradient(body, start_c, end_c)

    mask = Image.new("L", (w, h), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([(0, 0), (w - 1, h - 1)], radius=radius, fill=255)

    card_body = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    card_body.paste(body, (shadow_blur, shadow_blur), mask)
    card = Image.alpha_composite(card, card_body)

    highlight = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(highlight)
    hx = shadow_blur
    hy = shadow_blur
    border_w = 2
    hdraw.rounded_rectangle(
        [(hx + border_w, hy + border_w), (hx + w - border_w - 1, hy + h - border_w - 1)],
        radius=radius - border_w,
        outline=(255, 255, 255, 40),
        width=border_w,
    )
    card = Image.alpha_composite(card, highlight)

    draw = ImageDraw.Draw(card)
    cx = shadow_blur + w // 2

    emoji_y = shadow_blur + h * 0.28
    try:
        emoji_font = ImageFont.truetype("/System/Library/Fonts/Apple Color Emoji.ttc", emoji_size)
        e_bbox = draw.textbbox((0, 0), emoji, font=emoji_font)
        ew = e_bbox[2] - e_bbox[0]
        eh = e_bbox[3] - e_bbox[1]
        ex = cx - ew // 2
        ey = int(emoji_y - eh // 2)
        draw.text((ex, ey), emoji, font=emoji_font, embedded_color=True)
    except Exception:
        emoji_font = _resolve_font(emoji_size)
        e_bbox = draw.textbbox((0, 0), emoji, font=emoji_font)
        ew = e_bbox[2] - e_bbox[0]
        eh = e_bbox[3] - e_bbox[1]
        ex = cx - ew // 2
        ey = int(emoji_y - eh // 2)
        draw.text((ex, ey), emoji, font=emoji_font, fill=(255, 255, 255, 230))

    title_font = _resolve_font(title_size, bold=True)
    max_title_w = w - padding * 2
    title_lines = _wrap_text(topic, title_font, max_title_w, draw)
    line_h = title_size + 6
    title_start_y = shadow_blur + h * 0.52

    for i, line in enumerate(title_lines[:2]):
        bbox = draw.textbbox((0, 0), line, font=title_font)
        lw = bbox[2] - bbox[0]
        lx = cx - lw // 2
        ly = int(title_start_y + i * line_h - bbox[1])
        for dx, dy in [(2, 2), (1, 1)]:
            draw.text((lx + dx, ly + dy), line, font=title_font, fill=(0, 0, 0, 50))
        draw.text((lx, ly), line, font=title_font, fill=(255, 255, 255, 250))

    sub_font = _resolve_font(subtitle_size)
    s_bbox = draw.textbbox((0, 0), subtitle, font=sub_font)
    sw = s_bbox[2] - s_bbox[0]
    sx = cx - sw // 2
    sy = int(shadow_blur + h * 0.80 - s_bbox[1])
    draw.text((sx, sy), subtitle, font=sub_font, fill=(255, 255, 255, 180))

    return card


def _render_intro_frame(
    t: float,
    duration: float,
    bg_img: Image.Image,
    channel_text_img: Image.Image,
    guide_text_img: Image.Image,
    all_cards: List[Image.Image],
    target_idx: int,
    main_card: Image.Image,
) -> Image.Image:
    frame = bg_img.copy().convert("RGBA")
    draw = ImageDraw.Draw(frame)
    center_x = VIDEO_WIDTH // 2
    center_y = VIDEO_HEIGHT // 2 + 20

    if 0 < t < 2.0:
        if t < 0.9:
            alpha = _ease_out_cubic(t / 0.9)
        elif t > 1.4:
            alpha = 1.0 - _ease_out_cubic(min(1.0, (t - 1.4) / 0.5))
        else:
            alpha = 1.0
        c_show = channel_text_img.copy()
        r, g, b, a_old = c_show.split()
        c_show.putalpha(Image.eval(a_old, lambda v: int(v * alpha)))
        cx = (VIDEO_WIDTH - channel_text_img.size[0]) // 2
        cy = 170
        frame.paste(c_show, (cx, cy), c_show)

    slide_start = 1.2
    slide_end = 6.2
    select_start = 6.2
    card_center_y = center_y

    if slide_start <= t < select_start + 0.3:
        slide_dur = slide_end - slide_start
        if t < slide_end:
            progress = _ease_in_out_cubic(min(1.0, (t - slide_start) / slide_dur))
            global_offset = -0.3 + progress * (target_idx + 0.3)
        else:
            global_offset = float(target_idx)

        cards_to_render = []
        for idx in range(-1, len(all_cards) + 1):
            rel_pos = idx - global_offset
            if -1.8 < rel_pos < 1.8:
                cards_to_render.append((idx, rel_pos))

        for idx, rel_pos in sorted(cards_to_render, key=lambda x: -abs(x[1])):
            if idx < 0 or idx >= len(all_cards):
                if abs(rel_pos) > 1.2:
                    continue
                card = all_cards[min(max(idx, 0), len(all_cards) - 1)]
            else:
                card = all_cards[idx]
            cw, ch = card.size

            x_pos = center_x + rel_pos * SLIDE_SPACING
            y_pos = card_center_y

            abs_rp = abs(rel_pos)
            if abs_rp < 0.15:
                scale = 1.0
                alpha = 1.0
            else:
                p = min(1.0, (abs_rp - 0.15) / 1.2)
                scale = 1.0 - 0.30 * p
                alpha = 1.0 - 0.85 * p

            sw = int(cw * scale)
            sh = int(ch * scale)
            if sw < 15 or sh < 15 or alpha < 0.02:
                continue

            x = int(x_pos - sw / 2)
            y = int(y_pos - sh / 2)

            shown = card.copy()
            if sw != cw or sh != ch:
                shown = shown.resize((sw, sh), Image.LANCZOS)
            if alpha < 0.99:
                r, g, b, a_old = shown.split()
                shown.putalpha(Image.eval(a_old, lambda v: int(v * alpha)))
            frame.paste(shown, (x, y), shown)

    main_appear = select_start
    main_target_y = center_y
    if t >= main_appear:
        if t < main_appear + 0.15:
            local_t = (t - main_appear) / 0.15
            old_alpha = 1.0 - _ease_out_cubic(min(1.0, local_t))
            if old_alpha > 0.05:
                mw0, mh0 = all_cards[target_idx].size
                sw0 = int(mw0)
                sh0 = int(mh0)
                old_show = all_cards[target_idx].resize((sw0, sh0), Image.LANCZOS)
                r, g, b, a_old = old_show.split()
                old_show.putalpha(Image.eval(a_old, lambda v: int(v * old_alpha)))
                frame.paste(old_show, ((VIDEO_WIDTH - sw0)//2, main_target_y - sh0//2), old_show)

        local_t = min(1.0, (t - main_appear) / 0.9)
        if local_t > 0:
            scale = 0.6 + 0.4 * _ease_out_back(local_t)
            alpha = min(1.0, local_t * 2.0)
            mw, mh = main_card.size
            sw = int(mw * scale)
            sh = int(mh * scale)
            scaled = main_card.resize((sw, sh), Image.LANCZOS)
            r, g, b, a_old = scaled.split()
            scaled.putalpha(Image.eval(a_old, lambda v: int(v * alpha)))
            x = (VIDEO_WIDTH - sw) // 2
            y = main_target_y - sh // 2
            frame.paste(scaled, (x, y), scaled)

    guide_appear = 7.3
    if t >= guide_appear:
        local_t = min(1.0, (t - guide_appear) / 0.8)
        if local_t > 0:
            alpha = _ease_out_cubic(local_t)
            g_show = guide_text_img.copy()
            r, g, b, a_old = g_show.split()
            g_show.putalpha(Image.eval(a_old, lambda v: int(v * alpha)))
            gx = (VIDEO_WIDTH - guide_text_img.size[0]) // 2
            gy = main_target_y + main_card.size[1] // 2 + 70
            frame.paste(g_show, (gx, gy), g_show)

    return frame.convert("RGB")


def _prepare_assets(topic: str, template_id: str, output_dir: str):
    template = next((t for t in TEMPLATES if t["id"] == template_id), TEMPLATES[0])

    bg = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), (10, 10, 12))
    _draw_gradient(bg, template["start_color"], template["end_color"])
    accent = template["accent_color"]
    glow_layer = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    for gx, gy, gr, galpha in [
        (-100, -150, 450, 40),
        (VIDEO_WIDTH + 100, VIDEO_HEIGHT + 100, 550, 30),
    ]:
        for i in range(22):
            ratio = i / 22
            r = int(gr * ratio)
            a = int(galpha * (1 - ratio) * (1 - ratio))
            if a > 0:
                gdraw.ellipse([gx - r, gy - r, gx + r, gy + r],
                              fill=(accent[0], accent[1], accent[2], a))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow_layer).convert("RGB")
    draw = ImageDraw.Draw(bg)
    wm_font = _resolve_font(22)
    draw.text((70, 70), "@普通人的播客", font=wm_font, fill=(190, 200, 220))

    ch_w, ch_h = 600, 70
    channel_text = Image.new("RGBA", (ch_w, ch_h), (0, 0, 0, 0))
    chdraw = ImageDraw.Draw(channel_text)
    ch_font = _resolve_font(46, bold=True)
    ch_text = "普通人的播客"
    bb = chdraw.textbbox((0, 0), ch_text, font=ch_font)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    tx = (ch_w - tw) // 2
    ty = (ch_h - th) // 2 - bb[1]
    for dx, dy in [(3, 3), (2, 2), (1, 1)]:
        chdraw.text((tx + dx, ty + dy), ch_text, font=ch_font, fill=(0, 0, 0, 90))
    chdraw.text((tx, ty), ch_text, font=ch_font, fill=(255, 255, 255, 255))

    guide_w, guide_h = VIDEO_WIDTH - 160, 70
    guide_text = Image.new("RGBA", (guide_w, guide_h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(guide_text)
    g_font = _resolve_font(36)
    g_text = "今天我们要分享的话题是"
    bb = gdraw.textbbox((0, 0), g_text, font=g_font)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    tx = (guide_w - tw) // 2
    ty = (guide_h - th) // 2 - bb[1]
    for dx, dy in [(2, 2), (1, 1)]:
        gdraw.text((tx + dx, ty + dy), g_text, font=g_font, fill=(0, 0, 0, 90))
    gdraw.text((tx, ty), g_text, font=g_font, fill=(210, 225, 255, 245))

    rng = random.Random(hash(topic) % 9999)

    carousel_topics = []
    other_topics = [(t, s) for t, s in SLIDE_TOPICS if t != topic]
    rng.shuffle(other_topics)
    num_before = 4
    carousel_topics.extend(other_topics[:num_before])
    carousel_topics.append((topic, _get_topic_subtitle(topic)))

    shuffled_schemes = CARD_COLOR_SCHEMES.copy()
    rng.shuffle(shuffled_schemes)

    all_cards = []
    for idx, (ttitle, tsub) in enumerate(carousel_topics):
        scheme = shuffled_schemes[idx % len(shuffled_schemes)]
        if ttitle == topic:
            scheme = {"emoji": "🎙️", "start": (80, 150, 255), "end": (60, 100, 220)}
        card = _render_card(
            CARD_W, CARD_H, CARD_RADIUS,
            ttitle, tsub, scheme["emoji"], scheme["start"], scheme["end"],
            title_size=28, subtitle_size=17, emoji_size=68,
        )
        all_cards.append(card)

    target_idx = num_before
    main_subtitle = _get_topic_subtitle(topic)
    main_scheme = {"emoji": "🎙️", "start": (80, 150, 255), "end": (60, 100, 220)}
    main_card = _render_card(
        CARD_W + 40, CARD_H + 50, CARD_RADIUS + 4,
        topic, main_subtitle, main_scheme["emoji"], main_scheme["start"], main_scheme["end"],
        title_size=34, subtitle_size=20, emoji_size=82,
    )

    return bg, channel_text, guide_text, all_cards, target_idx, main_card


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def _detect_content_start(video_path: str) -> float:
    """检测视频旧片头结束点（如有），返回正式内容开始时间。"""
    try:
        # 复用 remotion-opening 里的检测脚本
        detect_dir = REMOTION_ROOT
        if detect_dir not in sys.path:
            sys.path.insert(0, detect_dir)
        from detect_content_start import detect

        return detect(video_path)
    except Exception:
        return 0.0


def _extract_first_frame(video_path: str, t: float, out_path: str) -> bool:
    ffmpeg = _find_exec("ffmpeg")
    r = subprocess.run(
        [ffmpeg, "-y", "-ss", str(t), "-i", video_path, "-frames:v", "1", out_path],
        capture_output=True, text=True,
    )
    return r.returncode == 0 and os.path.exists(out_path)


def _build_remotion_props(
    topic: str,
    template_id: str,
    output_dir: str,
    main_body_path: Optional[str] = None,
) -> dict:
    """构造 Remotion OpeningAnimation 所需的 props.json。"""
    template = next((t for t in TEMPLATES if t["id"] == template_id), TEMPLATES[0])
    accent = _rgb_to_hex(template["accent_color"])
    gradient_from = _rgb_to_hex(template["start_color"])
    gradient_to = _rgb_to_hex(template["end_color"])

    # 封面轮播：话题放中间（todayIndex=2），前后各两张其他话题
    rng = random.Random(hash(topic) % 9999)
    others = [(t, s) for t, s in SLIDE_TOPICS if t != topic]
    rng.shuffle(others)
    others = others[:4]
    cover_pairs = others[:2] + [(topic, _get_topic_subtitle(topic))] + others[2:4]

    schemes = CARD_COLOR_SCHEMES.copy()
    rng.shuffle(schemes)

    covers = []
    for i, (ttitle, tsub) in enumerate(cover_pairs):
        if ttitle == topic:
            emoji = "🎙️"
            from_c = gradient_from
            to_c = gradient_to
        else:
            scheme = schemes[i % len(schemes)]
            emoji = scheme["emoji"]
            from_c = _rgb_to_hex(scheme["start"])
            to_c = _rgb_to_hex(scheme["end"])
        covers.append({
            "title": ttitle,
            "subtitle": tsub,
            "emoji": emoji,
            "from": from_c,
            "to": to_c,
        })

    # 用主视频首帧作为放大转场落点，保证无缝衔接
    content_image = ""
    if main_body_path and os.path.exists(main_body_path):
        cs = _detect_content_start(main_body_path)
        frame_path = os.path.join(output_dir, "content_first_frame.jpg")
        if _extract_first_frame(main_body_path, cs, frame_path):
            with open(frame_path, "rb") as f:
                content_image = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")

    return {
        "channelName": "普通人的播客",
        "handle": "普通人的播客",
        "tagline": "每天一个真问题",
        "covers": covers,
        "todayIndex": 2,
        "todayTopic": topic,
        "accent": accent,
        "gradientFrom": gradient_from,
        "gradientTo": gradient_to,
        "avatar": "🎙️",
        "episodeNumber": 1,  # 后续可从后端传入真实集数
        "tags": ["个人观点·仅供参考", "认知觉醒 | 提升自己 | 思维模式"],
        "contentImage": content_image,
        "durationInFrames": 240,
    }


def generate_intro_video(
    topic: str,
    cover_path: str,
    intro_audio_path: str,
    template_id: str,
    output_dir: str,
    main_body_path: Optional[str] = None,
) -> str:
    """使用 Remotion 渲染固定开场动画，并混合 TTS 语音与背景音效。

    Args:
        topic: 播客主题
        cover_path: 封面图路径（兼容旧签名，当前未使用）
        intro_audio_path: TTS 语音文件路径
        template_id: 模板 ID，决定开场配色
        output_dir: 输出目录
        main_body_path: 主视频路径，用于抽取首帧做无缝转场落点
    Returns:
        intro.mp4 路径
    """
    ffmpeg = _find_exec("ffmpeg")

    # 1) 构造 Remotion props
    props = _build_remotion_props(topic, template_id, output_dir, main_body_path)
    props_path = os.path.join(output_dir, "remotion_props.json")
    with open(props_path, "w", encoding="utf-8") as f:
        json.dump(props, f, ensure_ascii=False)

    # 2) Remotion 渲染无声开场
    env = {**os.environ, "PATH": NODE_BIN + os.pathsep + os.environ.get("PATH", "")}
    silent_path = os.path.join(output_dir, "intro_silent.mp4")
    render_cmd = [
        os.path.join(NODE_BIN, "npx"), "remotion", "render",
        "OpeningAnimation", silent_path, "--props", props_path,
    ]
    r = subprocess.run(render_cmd, cwd=REMOTION_ROOT, env=env, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(silent_path):
        raise RuntimeError(f"Remotion 开场渲染失败:\n{r.stderr[-3000:]}")

    # 3) 把 TTS 语音和背景音效混进开场
    output_path = os.path.join(output_dir, "intro.mp4")
    audio_dur = _get_audio_duration(intro_audio_path)
    # TTS 延迟到字幕可见窗口（约 1.0s~5.0s）中部
    delay_ms = int(max(500, min(4000, 1000 + (5000 - 1000 - audio_dur * 1000) / 2)))

    if os.path.exists(OPENING_SFX):
        filt = (
            "[1:a]aformat=fltp,volume=0.45[sfx];"
            f"[2:a]aformat=fltp,adelay={delay_ms}|{delay_ms}[tts];"
            "[sfx][tts]amix=inputs=2:duration=first:dropout_transition=2[aud]"
        )
        mix_cmd = [
            ffmpeg, "-y", "-i", silent_path, "-i", OPENING_SFX, "-i", intro_audio_path,
            "-filter_complex", filt,
            "-map", "0:v:0", "-map", "[aud]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
            "-shortest", output_path,
        ]
    else:
        # 无音效时直接叠 TTS
        mix_cmd = [
            ffmpeg, "-y", "-i", silent_path, "-i", intro_audio_path,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
            "-shortest", output_path,
        ]
    r2 = subprocess.run(mix_cmd, capture_output=True, text=True)
    if r2.returncode != 0 or not os.path.exists(output_path):
        raise RuntimeError(f"开场音视混流失败:\n{r2.stderr[-3000:]}")

    # 清理中间帧
    for tmp in (silent_path, props_path):
        try:
            os.remove(tmp)
        except OSError:
            pass

    return output_path


def synthesize_intro_audio(topic: str, output_dir: str) -> str:
    import edge_tts
    import asyncio

    text = f"今天我们要分享的话题是，{topic}"
    voice = "zh-CN-YunxiNeural"
    output_path = os.path.join(output_dir, "intro_audio.mp3")

    async def _synth():
        communicate = edge_tts.Communicate(text, voice, rate="+0%")
        await communicate.save(output_path)

    asyncio.run(_synth())

    if not os.path.exists(output_path) or os.path.getsize(output_path) < 1000:
        raise RuntimeError("开头语音合成失败")
    return output_path


def offset_segments_time(segments: List[dict], offset: float) -> List[dict]:
    return [
        {**s, "start": s["start"] + offset, "end": s["end"] + offset}
        for s in segments
    ]


def concat_audio(intro_audio_path: str, main_audio_path: str, output_path: str) -> str:
    ffmpeg = _find_exec("ffmpeg")
    cmd = [
        ffmpeg, "-y",
        "-i", intro_audio_path,
        "-i", main_audio_path,
        "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[outa]",
        "-map", "[outa]",
        "-c:a", "libmp3lame",
        "-b:a", "192k",
        output_path,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"音频拼接失败:\n{r.stderr[-2000:]}")
    return output_path


def concat_videos(intro_path: str, main_path: str, output_path: str,
                  audio_path: str = None) -> str:
    """把开场 intro 和主视频拼接成最终成片。

    使用 filter_complex concat，统一缩放画面、重采样音频，避免两段视频
    音频参数不一致导致 concat demuxer 失败。
    """
    ffmpeg = _find_exec("ffmpeg")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    width, height = VIDEO_WIDTH, VIDEO_HEIGHT

    # 响度归一化目标（播客/短视频常用 -16 LUFS），保证开场与正文音量一致
    LN = "loudnorm=I=-16:TP=-1.5:LRA=11"

    if audio_path:
        # 兼容旧签名：如有外部音频，用外部音频替换主视频音轨
        filt = (
            f"[0:v]fps=30,scale={width}:{height},format=yuv420p,setsar=1[v0];"
            f"[1:v]fps=30,scale={width}:{height},format=yuv420p,setsar=1[v1];"
            f"[0:a]aresample=44100,{LN}[a0];[2:a]aresample=44100,{LN}[a1];"
            "[v0][a0][v1][a1]concat=n=2:v=1:a=1[vout][aout]"
        )
        cmd = [
            ffmpeg, "-y",
            "-i", intro_path, "-i", main_path, "-i", audio_path,
            "-filter_complex", filt,
            "-map", "[vout]", "-map", "[aout]",
        ]
    else:
        filt = (
            f"[0:v]fps=30,scale={width}:{height},format=yuv420p,setsar=1[v0];"
            f"[1:v]fps=30,scale={width}:{height},format=yuv420p,setsar=1[v1];"
            f"[0:a]aresample=44100,{LN}[a0];[1:a]aresample=44100,{LN}[a1];"
            "[v0][a0][v1][a1]concat=n=2:v=1:a=1[vout][aout]"
        )
        cmd = [
            ffmpeg, "-y",
            "-i", intro_path, "-i", main_path,
            "-filter_complex", filt,
            "-map", "[vout]", "-map", "[aout]",
        ]
    cmd.extend([
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        output_path,
    ])

    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"视频拼接失败:\n{r.stderr[-2000:]}")
    return output_path


def get_intro_duration(intro_video_path: str) -> float:
    return _get_audio_duration(intro_video_path)
