"""横屏播客渲染器：直接渲染 Remotion BroadcastLandscape 组件为最终成片。

取代旧的「PIL 合成竖屏主片 + Remotion OpeningAnimation 竖屏开头 + ffmpeg 拼接」
流水线。BroadcastLandscape 是一个自包含组件（含固定开头 + 固定首页正文 + 音轨），
后端只需一次性渲染即可，不再需要 PIL 合成与拼接。

与 remotion-opening/src/index.tsx 中 BROADCAST_FIXED 约定的固定内容保持一致：
  channelName / handle / accent / avatar / tagLeft / tagRight /
  volPrefix / titleFont / covers / todayIndex / introPrefix / introDurationInFrames / audioSrc
动态内容（每集不同）由后端逐集传入：
  episodeNumber / episodeTitle / titleHighlight / segments / durationInFrames / introAudioSrc
"""
import asyncio
import json
import math
import os
import shutil
import subprocess

from config import ASSETS_DIR

REMOTION_ROOT = "/Users/wang/Documents/POC/broadcast/remotion-opening"
NODE_BIN = "/Users/wang/.workbuddy/binaries/node/versions/22.22.2/bin"
PUBLIC_DIR = os.path.join(REMOTION_ROOT, "public")
FPS = 30
COMPOSITION_ID = "BroadcastLandscape"

# 固定内容（改一次全局生效，勿按单集传参）
FIXED = {
    "channelName": "个人成长录",
    "handle": "个人成长录",
    "accent": "#4f8cff",
    "avatar": "channel_avatar.jpg",
    "tagLeft": "个人观点·仅供参考",
    "tagRight": ["认知觉醒", "提升自己", "思维模式"],
    "volPrefix": "vol.",
    "titleFont": "'Kaiti SC','STKaiti','Songti SC','SimSun',serif",
    "covers": None,            # 用组件默认 sampleCovers（含动态今日封面）
    "todayIndex": None,        # 由组件根据 episodeTitle 自动选中动态封面
    "introPrefix": "今天我们来聊聊",
    "introDurationInFrames": 90,   # 固定开头 3s
}


def _find_exec(name: str) -> str:
    for candidate in [f"/opt/homebrew/bin/{name}", name]:
        try:
            subprocess.run([candidate, "-version"], capture_output=True, check=True)
            return candidate
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    raise RuntimeError(f"未找到 {name}，请先安装：brew install ffmpeg")


def _get_audio_duration(audio_path: str) -> float:
    ffprobe = _find_exec("ffprobe")
    result = subprocess.run(
        [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", audio_path],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def _next_episode_number() -> int:
    """持久化集数计数器：每次生成自增，保证 vol.N 连续。"""
    counter_path = os.path.join(ASSETS_DIR, "episode_counter.txt")
    try:
        n = int(open(counter_path, "r").read().strip() or "0") if os.path.exists(counter_path) else 0
        n += 1
        with open(counter_path, "w") as f:
            f.write(str(n))
        return n
    except Exception:
        return 1


def _synthesize_intro_audio(topic: str, task_dir: str) -> str | None:
    """用 edge-tts 合成固定开场白「今天我们来聊聊{topic}」的配音。

    返回音频路径；失败时返回 None（降级：开头无配音，正片仍正常播放）。
    """
    try:
        import edge_tts

        prefix = FIXED.get("introPrefix", "今天我们来聊聊")
        text = f"{prefix}{topic}"
        output_path = os.path.join(task_dir, "intro_audio.mp3")
        voice = "zh-CN-YunxiNeural"

        async def _run():
            communicate = edge_tts.Communicate(text, voice, rate="+0%")
            await communicate.save(output_path)

        asyncio.run(_run())
        if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
            return output_path
    except Exception as e:
        print(f"[landscape_renderer] 开场白 TTS 合成失败（降级无开场白配音）: {e}")
    return None


def render_broadcast_landscape(
    topic: str,
    segments: list,
    audio_path: str,
    task_dir: str,
    task_id: str,
    episode_number: int = None,
    title_highlight: list = None,
) -> str:
    """渲染横屏 BroadcastLandscape 为 output.mp4。

    Args:
        topic: 本集标题（同时作为开场白与今日封面主题）
        segments: TTS 输出的字幕段（{text,start,end,hook?}），start/end 为音频秒数
        audio_path: 主音频 mp3 路径
        task_dir: 任务输出目录
        task_id: 任务 ID（用于临时音频命名，避免并发冲突）
        episode_number: 集数（缺省时自动递增）

    Returns:
        output.mp4 绝对路径
    """
    ffmpeg = _find_exec("ffmpeg")
    intro_sec = FIXED["introDurationInFrames"] / FPS

    # 1. 合成固定开场白配音（降级：失败则开头无声音）
    intro_audio_path = _synthesize_intro_audio(topic, task_dir)

    # 1.1 让开头段时长跟随开场白配音真实时长，避免正片音频被「顶」出重叠。
    #     至少保留 FIXED 默认帧数（给封面横移/开场白动画留足时间）。
    intro_frames = FIXED["introDurationInFrames"]
    if intro_audio_path:
        try:
            intro_dur = _get_audio_duration(intro_audio_path)
            intro_frames = max(
                FIXED["introDurationInFrames"],
                int(math.ceil(intro_dur * FPS)),
            )
        except Exception:
            pass

    # 2. 字幕段保持原值（不偏移）：组件内用 Sequence 延迟正片音频到开头段结束后，
    #    tSec = frame/fps 在 homeFrame 阶段自然对齐正片音频时间线
    render_segs = [
        {
            "text": s.get("text", ""),
            "start": round(s.get("start") or 0, 3),
            "end": round(s.get("end") or 0, 3),
            "hook": bool(s.get("hook", False)),
        }
        for s in segments
    ]

    # 3. 拷贝音频到 Remotion public（<Audio> 用 staticFile 要求文件在 public 下）
    audio_name = f"task_audio_{task_id}.mp3"
    public_audio = os.path.join(PUBLIC_DIR, audio_name)
    shutil.copy2(audio_path, public_audio)  # 正片音频：不再前插静音

    intro_audio_name = None
    if intro_audio_path:
        intro_audio_name = f"task_intro_{task_id}.mp3"
        public_intro = os.path.join(PUBLIC_DIR, intro_audio_name)
        shutil.copy2(intro_audio_path, public_intro)

    # 4. 总帧数 = 开头段 + 正文时长（正文音频从开头段结束后才开始播放）
    audio_dur = _get_audio_duration(audio_path)
    duration_in_frames = intro_frames + int(math.ceil(audio_dur * FPS))
    if duration_in_frames < intro_frames + 30:
        duration_in_frames = intro_frames + 30

    # 5. 组装 props（固定内容 + 动态内容）
    props = {
        **FIXED,
        "introDurationInFrames": intro_frames,   # 动态：跟随开场白配音真实时长
        "episodeNumber": episode_number or _next_episode_number(),
        "episodeTitle": topic,
        "titleHighlight": title_highlight or [],
        "segments": render_segs,
        "audioSrc": audio_name,
        "durationInFrames": duration_in_frames,
    }
    if intro_audio_name:
        props["introAudioSrc"] = intro_audio_name
    # 移除值为 None 的键，让组件回退到默认（covers/todayIndex）
    props = {k: v for k, v in props.items() if v is not None}

    props_path = os.path.join(task_dir, "landscape_props.json")
    with open(props_path, "w", encoding="utf-8") as f:
        json.dump(props, f, ensure_ascii=False)

    output_path = os.path.join(task_dir, "output.mp4")
    env = {**os.environ, "PATH": NODE_BIN + os.pathsep + os.environ.get("PATH", "")}
    render_cmd = [
        os.path.join(NODE_BIN, "npx"), "remotion", "render",
        COMPOSITION_ID, output_path, "--props", props_path,
    ]
    try:
        r = subprocess.run(render_cmd, cwd=REMOTION_ROOT, env=env, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(output_path):
            raise RuntimeError(
                f"BroadcastLandscape 渲染失败:\n{r.stderr[-4000:]}\nSTDOUT:\n{r.stdout[-2000:]}"
            )
    finally:
        # 清理 public 中的临时音频与 props 中间文件
        for tmp in (public_audio, props_path):
            try:
                os.remove(tmp)
            except OSError:
                pass
        if intro_audio_name:
            try:
                os.remove(os.path.join(PUBLIC_DIR, intro_audio_name))
            except OSError:
                pass

    return output_path


COVER_COMPOSITION_ID = "PodcastCover"
# 多比例封面配置：(Composition ID, 输出文件名, 描述)
COVER_RATIOS = [
    ("PodcastCover",  "cover.png",      "16:9 横屏"),
    ("PodcastCover43", "cover_4x3.png",  "4:3 横屏"),
    ("PodcastCover34", "cover_3x4.png",  "3:4 竖屏"),
]


def render_podcast_cover(
    topic: str,
    episode_number: int = None,
    title_highlight: list = None,
    output_dir: str = None,
    # 以下为封面扩展字段（每期可自定义，不传则用默认值）
    hook_tag: str = None,
    subtitle: str = None,
    section_left_title: str = None,
    formulas: list[dict] = None,
    section_right_title: str = None,
    benefits: list[dict] = None,
) -> list[str]:
    """渲染播客封面模板（PodcastCover）为多种比例的 PNG。

    用 Remotion still 命令渲染 PodcastCover 组件的 frame 0（静态图）。
    封面使用固定底图 cover_background.jpg（宇航员插画），每期切换全部文字内容。
    同时输出三种比例：16:9(1920×1080)、4:3(1440×1080)、3:4(1080×1440)。

    Args:
        topic: 本集主标题
        episode_number: 期数（缺省则自动递增）
        title_highlight: 标题中需高亮的词列表
        output_dir: 输出目录（默认用 ASSETS_DIR）
        hook_tag: 左上角钩子标签（如 "小白也能用"）
        subtitle: 副标题（黄色刷子背景条）
        section_left_title: 左侧面板标题（如 "3大底层思维工具"）
        formulas: 公式卡片列表 [{"name":"...","desc":"..."}, ...]
        section_right_title: 右侧面板标题（如 "本期你将获得"）
        benefits: 收获列表 [{"title":"...","desc":"..."}, ...]

    Returns:
        生成的封面 PNG 绝对路径列表 [cover_16x9, cover_4x3, cover_3x4]
    """
    if output_dir is None:
        output_dir = ASSETS_DIR

    ep = episode_number or _next_episode_number()
    # 组装完整 props：必填 + 可选（不传的字段组件会用空值/默认样式兜底）
    props: dict = {
        "episodeNumber": ep,
        "episodeTitle": topic,
        "titleHighlight": title_highlight or [],
    }
    if hook_tag is not None:
        props["hookTag"] = hook_tag
    if subtitle is not None:
        props["subtitle"] = subtitle
    if section_left_title is not None:
        props["sectionLeftTitle"] = section_left_title
    if formulas is not None:
        props["formulas"] = formulas
    if section_right_title is not None:
        props["sectionRightTitle"] = section_right_title
    if benefits is not None:
        props["benefits"] = benefits

    props_path = os.path.join(output_dir, "cover_props.json")
    with open(props_path, "w", encoding="utf-8") as f:
        json.dump(props, f, ensure_ascii=False)

    env = {**os.environ, "PATH": NODE_BIN + os.pathsep + os.environ.get("PATH", "")}
    outputs: list[str] = []

    for comp_id, filename, _desc in COVER_RATIOS:
        output_path = os.path.join(output_dir, filename)
        cmd = [
            os.path.join(NODE_BIN, "npx"), "remotion", "still",
            comp_id,
            "--frame", "0",
            "--output", output_path,
            "--props", props_path,
        ]
        try:
            r = subprocess.run(cmd, cwd=REMOTION_ROOT, env=env, capture_output=True, text=True)
            if r.returncode != 0 or not os.path.exists(output_path):
                print(f"[landscape_renderer] 封面渲染失败 ({comp_id}):\n{r.stderr[-2000:]}")
            else:
                outputs.append(output_path)
        except Exception as e:
            print(f"[landscape_renderer] 封面渲染异常 ({comp_id}): {e}")

    try:
        os.remove(props_path)
    except OSError:
        pass

    return outputs
