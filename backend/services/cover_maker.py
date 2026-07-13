"""图像生成模块：正方形圆角封面、模糊背景、标题区、波形、字幕。

整体视觉风格参考播客播放界面：
- 背景：封面图模糊放大 + 暗色遮罩
- 中部：正方形圆角封面（带外发光）
- 下方：主标题（大白字）+ 频道名（小灰字）
- 底部：动态波形 + 进度条 + 时间文字
"""
import math
import os
import random
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import TEMPLATES_DIR, FONTS_DIR, VIDEO_WIDTH, VIDEO_HEIGHT

# ========== 模板定义 ==========
TEMPLATES = [
    {
        "id": "deep_blue",
        "name": "深蓝专业",
        "start_color": (25, 40, 90),
        "end_color": (15, 20, 40),
        "title_color": (255, 255, 255),
        "accent_color": (80, 140, 255),
    },
    {
        "id": "warm_orange",
        "name": "暖橙活力",
        "start_color": (200, 70, 20),
        "end_color": (60, 20, 10),
        "title_color": (255, 255, 255),
        "accent_color": (255, 160, 60),
    },
    {
        "id": "forest_green",
        "name": "森林自然",
        "start_color": (30, 90, 60),
        "end_color": (10, 30, 20),
        "title_color": (255, 255, 255),
        "accent_color": (80, 200, 140),
    },
]

# macOS 系统中文字体候选
FONT_CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]

# 布局常量
SQUARE_SIZE = 680          # 正方形封面边长
COVER_RADIUS = 20          # 封面圆角
COVER_Y = 240              # 封面顶部 Y 坐标
TITLE_Y = 940              # 标题顶部 Y 坐标
WAVEFORM_Y = 1120          # 波形顶部 Y 坐标（上移，避开抖音底部UI）
WAVEFORM_HEIGHT = 70       # 波形高度
CHANNEL_NAME = "每日博客"  # 默认频道名


def _resolve_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """加载中文字体。"""
    candidates = FONT_CANDIDATES if not bold else [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int,
               draw: ImageDraw.ImageDraw) -> List[str]:
    """按像素宽度自动换行。"""
    lines = []
    current = ""
    for char in text:
        candidate = current + char
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] > max_width and current:
            lines.append(current)
            current = char
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _draw_gradient(img: Image.Image, start_color: tuple, end_color: tuple) -> None:
    """在图片上绘制垂直渐变（从 start 到 end）。"""
    width, height = img.size
    draw = ImageDraw.Draw(img)
    for y in range(height):
        ratio = y / max(height - 1, 1)
        r = int(start_color[0] + (end_color[0] - start_color[0]) * ratio)
        g = int(start_color[1] + (end_color[1] - start_color[1]) * ratio)
        b = int(start_color[2] + (end_color[2] - start_color[2]) * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))


def list_templates() -> List[dict]:
    """返回可用模板列表。"""
    return [{"id": t["id"], "name": t["name"]} for t in TEMPLATES]


# ========== 1. 正方形圆角封面 ==========

def make_square_cover(topic: str, template_id: str, output_dir: str) -> str:
    """生成正方形圆角封面图（带渐变背景+主题文字）。

    Args:
        topic: 博客主题
        template_id: 模板 ID
        output_dir: 输出目录

    Returns:
        cover_square.png 路径
    """
    template = next((t for t in TEMPLATES if t["id"] == template_id), TEMPLATES[0])
    size = SQUARE_SIZE
    img = Image.new("RGB", (size, size))
    _draw_gradient(img, template["start_color"], template["end_color"])
    draw = ImageDraw.Draw(img)

    # 装饰性元素：顶部和底部的细横线
    line_y = 80
    draw.line([(size // 2 - 60, line_y), (size // 2 + 60, line_y)],
              fill=(255, 255, 255, 180), width=2)
    draw.line([(size // 2 - 60, size - line_y), (size // 2 + 60, size - line_y)],
              fill=(255, 255, 255, 180), width=2)

    # 标题：自动换行、居中、大号字
    title_font = _resolve_font(72, bold=True)
    max_title_width = size - 120
    title_lines = _wrap_text(topic, title_font, max_title_width, draw)
    line_height = 96
    total_height = len(title_lines) * line_height
    start_y = (size - total_height) // 2

    for i, line in enumerate(title_lines):
        bbox = draw.textbbox((0, 0), line, font=title_font)
        line_width = bbox[2] - bbox[0]
        x = (size - line_width) // 2
        y = start_y + i * line_height
        # 文字阴影
        draw.text((x + 2, y + 2), line, font=title_font, fill=(0, 0, 0, 160))
        draw.text((x, y), line, font=title_font, fill=template["title_color"])

    # 底部小标签
    label_font = _resolve_font(28)
    label = CHANNEL_NAME
    bbox = draw.textbbox((0, 0), label, font=label_font)
    label_w = bbox[2] - bbox[0]
    label_x = (size - label_w) // 2
    draw.text((label_x, size - 110), label, font=label_font,
              fill=template["title_color"])

    # 保存为圆角版本
    cover_path = os.path.join(output_dir, "cover_square.png")
    rounded = _round_corners(img, COVER_RADIUS)
    rounded.save(cover_path, "PNG")
    return cover_path


def _round_corners(img: Image.Image, radius: int) -> Image.Image:
    """给图片加圆角（返回 RGBA）。"""
    img = img.convert("RGBA")
    mask = Image.new("L", img.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([(0, 0), img.size], radius=radius, fill=255)
    img.putalpha(mask)
    return img


def prepare_custom_cover(image_path: str, output_dir: str) -> str:
    """将用户上传的任意图片处理为标准正方形圆角封面。

    - 居中裁剪为正方形
    - 缩放到 SQUARE_SIZE
    - 加圆角
    - 保存为 cover_square.png

    Args:
        image_path: 用户上传图片路径
        output_dir: 输出目录

    Returns:
        cover_square.png 路径
    """
    img = Image.open(image_path).convert("RGB")
    w, h = img.size

    # 居中裁剪为正方形
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side))

    # 缩放到标准尺寸
    img = img.resize((SQUARE_SIZE, SQUARE_SIZE), Image.LANCZOS)

    # 加圆角
    rounded = _round_corners(img, COVER_RADIUS)

    out_path = os.path.join(output_dir, "cover_square.png")
    rounded.save(out_path, "PNG")
    return out_path


# ========== 2. 模糊化全屏背景 ==========

def make_blurred_background(cover_path: str, template_id: str, output_dir: str) -> str:
    """生成模糊化全屏背景（封面放大模糊 + 暗色遮罩 + 渐变叠加）。

    Args:
        cover_path: 正方形封面路径
        template_id: 模板 ID（取暗色作为遮罩色）

    Returns:
        background.png 路径
    """
    template = next((t for t in TEMPLATES if t["id"] == template_id), TEMPLATES[0])
    bg = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), (10, 10, 12))

    # 将封面放大并铺满屏幕，然后模糊
    cover = Image.open(cover_path).convert("RGB")
    # 按短边缩放铺满
    scale = max(VIDEO_WIDTH / cover.width, VIDEO_HEIGHT / cover.height) * 1.1
    new_size = (int(cover.width * scale), int(cover.height * scale))
    cover_scaled = cover.resize(new_size, Image.LANCZOS)
    # 居中裁剪
    x = (new_size[0] - VIDEO_WIDTH) // 2
    y = (new_size[1] - VIDEO_HEIGHT) // 2
    cover_cropped = cover_scaled.crop((x, y, x + VIDEO_WIDTH, y + VIDEO_HEIGHT))
    # 高斯模糊
    cover_blurred = cover_cropped.filter(ImageFilter.GaussianBlur(radius=30))

    # 合成：模糊封面 + 暗色遮罩（70% 不透明度）
    bg.paste(cover_blurred, (0, 0))
    overlay = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0, 180))
    bg = Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")

    bg_path = os.path.join(output_dir, "background.png")
    bg.save(bg_path, "PNG")
    return bg_path


# ========== 3. 标题区 ==========

def make_title_image(topic: str, output_dir: str) -> str:
    """生成标题区图片（主标题 + 频道名），透明背景。

    Returns:
        title.png 路径（宽度 = VIDEO_WIDTH，高度 = 200）
    """
    width = VIDEO_WIDTH
    height = 200
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 主标题
    title_font = _resolve_font(56, bold=True)
    max_width = width - 160
    lines = _wrap_text(topic, title_font, max_width, draw)
    line_height = 72
    total_h = len(lines) * line_height
    start_y = 0

    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=title_font)
        line_w = bbox[2] - bbox[0]
        x = (width - line_w) // 2
        y = start_y + i * line_height
        # 文字阴影
        draw.text((x + 2, y + 2), line, font=title_font, fill=(0, 0, 0, 200))
        draw.text((x, y), line, font=title_font, fill=(255, 255, 255, 255))

    # 频道名
    sub_font = _resolve_font(32)
    sub_text = CHANNEL_NAME + " · 每日更新"
    bbox = draw.textbbox((0, 0), sub_text, font=sub_font)
    sub_w = bbox[2] - bbox[0]
    sub_x = (width - sub_w) // 2
    sub_y = start_y + total_h + 20
    draw.text((sub_x, sub_y), sub_text, font=sub_font,
              fill=(170, 170, 180, 255))

    title_path = os.path.join(output_dir, "title.png")
    img.save(title_path, "PNG")
    return title_path


# ========== 4. 动态波形 ==========

def render_waveform_frames(duration: float, fps: int, output_dir: str) -> List[str]:
    """生成动态波形帧序列（白噪音柱状波形，循环动画）。

    思路：生成一组随机柱高（约 60 根柱子），每帧做相位偏移模拟跳动，
    再叠加随音频时间的整体振幅包络（前 10% 渐入，后 10% 渐出）。

    Args:
        duration: 总时长（秒）
        fps: 帧率
        output_dir: 输出目录

    Returns:
        帧图片路径列表，每帧宽度 VIDEO_WIDTH，高度 WAVEFORM_HEIGHT + 20
    """
    total_frames = int(duration * fps)
    num_bars = 60
    bar_width = 8
    gap = 6
    total_wave_width = num_bars * bar_width + (num_bars - 1) * gap
    start_x = (VIDEO_WIDTH - total_wave_width) // 2

    # 生成基础柱高数组（随机值，作为底层）
    random.seed(42)
    base_heights = [random.uniform(0.2, 0.9) for _ in range(num_bars)]

    frame_paths = []
    frame_dir = os.path.join(output_dir, "wave_frames")
    os.makedirs(frame_dir, exist_ok=True)

    frame_h = WAVEFORM_HEIGHT + 20
    mid_y = frame_h // 2

    for i in range(total_frames):
        t = i / fps  # 当前时间（秒）
        # 振幅包络：前 0.5s 渐入，后 0.5s 渐出
        envelope = 1.0
        if t < 0.5:
            envelope = t / 0.5
        elif t > duration - 0.5:
            envelope = max(0.0, (duration - t) / 0.5)

        # 每根柱子的相位偏移，模拟跳动
        phase = t * 4.0  # 跳动速度
        img = Image.new("RGBA", (VIDEO_WIDTH, frame_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        for bi in range(num_bars):
            # 正弦扰动 + 基础高度
            wave = math.sin(phase + bi * 0.4) * 0.3 + 0.5
            h_ratio = base_heights[bi] * 0.4 + wave * 0.6
            h_ratio = max(0.1, min(1.0, h_ratio * envelope))
            bar_h = int(WAVEFORM_HEIGHT * h_ratio)

            x = start_x + bi * (bar_width + gap)
            y_top = mid_y - bar_h // 2
            y_bot = mid_y + bar_h // 2

            # 柱子：圆角矩形
            draw.rounded_rectangle(
                [(x, y_top), (x + bar_width, y_bot)],
                radius=bar_width // 2,
                fill=(255, 255, 255, 220),
            )

        # 左侧当前时间（参考图左侧的"12:31"样式，此处留位置给进度条层处理）
        frame_path = os.path.join(frame_dir, f"wave_{i:04d}.png")
        img.save(frame_path, "PNG")
        frame_paths.append(frame_path)

    return frame_paths


# ========== 5. 进度条 + 时间文字 ==========

def render_progress_frame(duration: float, output_dir: str) -> str:
    """生成单帧静态进度条底图（灰色背景条），进度填充由 FFmpeg 动态绘制。

    Returns:
        progress_base.png 路径
    """
    width = VIDEO_WIDTH
    height = 100
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 进度条背景（细灰色线）
    bar_y = 30
    bar_h = 2
    left = 80
    right = width - 80
    draw.rounded_rectangle(
        [(left, bar_y), (right, bar_y + bar_h)],
        radius=1,
        fill=(80, 80, 90, 255),
    )

    base_path = os.path.join(output_dir, "progress_base.png")
    img.save(base_path, "PNG")
    return base_path


def format_time(seconds: float) -> str:
    """将秒数格式化为 MM:SS。"""
    s = int(seconds)
    m = s // 60
    s = s % 60
    return f"{m:02d}:{s:02d}"


# ========== 6. 字幕（滚动效果） ==========

def _render_two_line_subtitle(lines: List[str], speaker: str, output_path: str,
                               width: int = VIDEO_WIDTH, height: int = 200) -> str:
    """渲染只有两行文字的字幕帧（用于滚动效果）。

    样式：半透明底栏 + 加粗白字 + 说话人彩色标签。
    始终固定显示 2 行，底栏高度固定。
    """
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font = _resolve_font(46, bold=True)
    max_text_width = width - 240
    speaker_tag_h = 32
    tag_padding_x = 14
    line_height = 62

    # 固定底栏尺寸（两行高度）
    bar_padding_y = 20
    bar_height = 2 * line_height + bar_padding_y * 2 + speaker_tag_h + 8
    bar_radius = 16

    # 底栏宽度按最长行计算
    max_line_w = 0
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        w = bbox[2] - bbox[0]
        if w > max_line_w:
            max_line_w = w
    bar_width = min(width - 80, max(max_line_w + 80, 360))

    bar_x = (width - bar_width) // 2
    bar_y = (height - bar_height) // 2

    # 半透明底栏
    draw.rounded_rectangle(
        [bar_x, bar_y, bar_x + bar_width, bar_y + bar_height],
        radius=bar_radius,
        fill=(0, 0, 0, 180),
    )

    # 说话人标签
    if speaker == "A":
        tag_color = (79, 140, 255, 230)
        tag_text = "A"
    else:
        tag_color = (255, 99, 132, 230)
        tag_text = "B"

    tag_font = _resolve_font(22, bold=True)
    tag_text_bbox = draw.textbbox((0, 0), tag_text, font=tag_font)
    tag_w = tag_text_bbox[2] - tag_text_bbox[0] + tag_padding_x * 2
    tag_h = speaker_tag_h
    tag_x = bar_x + 20
    tag_y = bar_y + 14

    draw.rounded_rectangle(
        [tag_x, tag_y, tag_x + tag_w, tag_y + tag_h],
        radius=tag_h // 2,
        fill=tag_color,
    )
    tag_text_x = tag_x + tag_padding_x
    tag_text_y = tag_y + (tag_h - (tag_text_bbox[3] - tag_text_bbox[1])) // 2 - tag_text_bbox[1]
    draw.text((tag_text_x, tag_text_y), tag_text, font=tag_font, fill=(255, 255, 255, 255))

    # 文字区域起始 Y
    text_start_y = tag_y + tag_h + 10

    # 画两行文字
    shadow_offset = 2
    for i, line in enumerate(lines[:2]):
        bbox = draw.textbbox((0, 0), line, font=font)
        line_w = bbox[2] - bbox[0]
        x = (width - line_w) // 2
        y = text_start_y + i * line_height - bbox[1]

        # 阴影
        draw.text((x + shadow_offset, y + shadow_offset), line,
                  font=font, fill=(0, 0, 0, 150))
        # 主文字
        draw.text((x, y), line, font=font, fill=(255, 255, 255, 255))

    img.save(output_path, "PNG")
    return output_path


def render_subtitles(segments: List[dict], output_dir: str) -> List[dict]:
    """批量渲染字幕，支持滚动效果 + 说话人切换空白间隔。

    规则：
    - 每句字幕比语音早 0.1s 出现、晚 0.15s 消失（给观众反应时间）
    - 说话人切换时，中间留 0.3s 空白间隔，清晰区分不同说话人
    - 超过 2 行的台词自动拆成多帧滚动显示

    Returns:
        展开后的字幕帧列表，每项包含：
        {"path": "...", "start": float, "end": float}
    """
    font = _resolve_font(46, bold=True)
    from PIL import ImageDraw
    draw = ImageDraw.Draw(__import__("PIL").Image.new("RGBA", (10, 10)))
    max_text_width = VIDEO_WIDTH - 240

    # 字幕时序参数（秒）
    APPEAR_EARLY = 0.10      # 字幕比语音早出现
    DISAPPEAR_LATE = 0.15   # 字幕比语音晚消失
    SPEAKER_GAP = 0.30      # 说话人切换时的空白间隔

    frames = []
    frame_idx = 0

    for seg_idx, seg in enumerate(segments):
        text = seg["text"]
        speaker = seg.get("speaker", "A")
        raw_start = seg["start"]
        raw_end = seg["end"]

        # 基础字幕时间
        sub_start = max(0.0, raw_start - APPEAR_EARLY)
        sub_end = raw_end + DISAPPEAR_LATE

        # 说话人切换时，插入空白间隔
        if seg_idx > 0:
            prev_speaker = segments[seg_idx - 1].get("speaker", "A")
            if prev_speaker != speaker:
                # 缩短上一段字幕的结束时间（让它提前消失）
                if frames:
                    prev = frames[-1]
                    # 上一段语音结束时间
                    prev_raw_end = segments[seg_idx - 1]["end"]
                    # 让上一段字幕在语音结束时就消失（不再延后）
                    prev["end"] = prev_raw_end
                    # 当前段字幕延后出现（等空白间隔后再出来）
                    sub_start = max(sub_start, prev["end"] + SPEAKER_GAP)

        lines = _wrap_text(text, font, max_text_width, draw)
        sub_duration = sub_end - sub_start

        if len(lines) <= 2:
            display_lines = lines + [""] * (2 - len(lines))
            path = os.path.join(output_dir, f"sub_{frame_idx:04d}.png")
            _render_two_line_subtitle(display_lines, speaker, path)
            frames.append({"path": path, "start": sub_start, "end": sub_end})
            frame_idx += 1
        else:
            # 长句滚动
            num_frames = len(lines) - 1
            hold_time = 0.3
            remaining = max(0.0, sub_duration - hold_time * 2)
            if num_frames <= 2:
                per_frame = sub_duration / num_frames
                frame_times = [sub_start + i * per_frame for i in range(num_frames + 1)]
            else:
                middle_frames = num_frames - 2
                middle_per = remaining / middle_frames if middle_frames > 0 else remaining
                frame_times = [sub_start]
                frame_times.append(sub_start + hold_time)
                for i in range(middle_frames):
                    frame_times.append(frame_times[-1] + middle_per)
                frame_times.append(sub_end)

            for i in range(num_frames):
                display_lines = [lines[i], lines[i + 1]]
                path = os.path.join(output_dir, f"sub_{frame_idx:04d}.png")
                _render_two_line_subtitle(display_lines, speaker, path)
                frames.append({
                    "path": path,
                    "start": frame_times[i],
                    "end": frame_times[i + 1],
                })
                frame_idx += 1

    return frames
