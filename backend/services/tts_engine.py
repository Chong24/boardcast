"""TTS 引擎：用 edge-tts 生成男女双声轨，拼接为完整音频并输出 SRT 字幕。"""
import os
import re
import tempfile
from typing import List, Tuple

import edge_tts
from pydub import AudioSegment

# 显式指定 ffmpeg / ffprobe 路径，避免 pydub 找不到
_FFMPEG_PATH = "/opt/homebrew/bin/ffmpeg"
_FFPROBE_PATH = "/opt/homebrew/bin/ffprobe"
if os.path.exists(_FFMPEG_PATH):
    AudioSegment.converter = _FFMPEG_PATH
# 把 ffprobe 所在目录加到 PATH，pydub 用 which() 查找
if os.path.exists(_FFPROBE_PATH):
    _homebrew_bin = os.path.dirname(_FFPROBE_PATH)
    if _homebrew_bin not in os.environ.get("PATH", ""):
        os.environ["PATH"] = _homebrew_bin + ":" + os.environ.get("PATH", "")

MALE_VOICE = "zh-CN-YunxiNeural"
FEMALE_VOICE = "zh-CN-XiaoxiaoNeural"
TTS_RATE = "+15%"  # 语速，正值加快，负值放慢


def _format_srt_time(seconds: float) -> str:
    """将秒数格式化为 SRT 时间戳 HH:MM:SS,mmm。"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _build_srt(segments: List[Tuple[float, float, str]]) -> str:
    """根据 [(start, end, text), ...] 生成 SRT 字幕字符串。"""
    lines = []
    for idx, (start, end, text) in enumerate(segments, 1):
        lines.append(str(idx))
        lines.append(f"{_format_srt_time(start)} --> {_format_srt_time(end)}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines)


async def _synthesize_one(text: str, voice: str, out_path: str, rate: str = "+0%") -> None:
    """用 edge-tts 合成单句音频到指定路径。"""
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(out_path)


def _synthesize_with_retry(text: str, voice: str, out_path: str,
                           rate: str, max_retries: int = 2) -> bool:
    """带重试的单句 TTS 合成。成功返回 True，全部失败返回 False。"""
    import asyncio
    for attempt in range(max_retries):
        try:
            asyncio.run(_synthesize_one(text, voice, out_path, rate))
            if os.path.exists(out_path) and os.path.getsize(out_path) > 100:
                return True
        except Exception:
            if attempt == max_retries - 1:
                return False
    return False


def synthesize(script: List[dict], output_dir: str) -> Tuple[str, str, List[dict]]:
    """将对话文稿合成为完整音频 + SRT 字幕。

    Args:
        script: [{"speaker": "A"/"B", "text": "..."}]
        output_dir: 产物输出目录

    Returns:
        (audio_path, srt_path, segments)
        segments 形如 [{"speaker", "text", "start", "end"}]
    """
    audio_path = os.path.join(output_dir, "audio.mp3")
    srt_path = os.path.join(output_dir, "subtitle.srt")

    tmp_dir = tempfile.mkdtemp(prefix="tts_")
    segments: List[dict] = []
    combined = AudioSegment.empty()
    cursor = 0.0  # 当前累计时间（秒）

    try:
        for idx, item in enumerate(script):
            text = item["text"].strip()
            # 跳过空文本或只有标点的情况，避免 edge-tts 报错
            if not text or not re.search(r'[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af\w]', text):
                # 生成 0.5 秒的静音占位，保持节奏
                silent = AudioSegment.silent(duration=500)
                start = cursor
                end = cursor + 0.5
                cursor = end
                segments.append({
                    "speaker": item["speaker"],
                    "text": item["text"],
                    "start": round(start, 3),
                    "end": round(end, 3),
                })
                combined += silent
                continue

            voice = MALE_VOICE if item["speaker"] == "A" else FEMALE_VOICE
            tmp_file = os.path.join(tmp_dir, f"seg_{idx:03d}.mp3")

            success = _synthesize_with_retry(text, voice, tmp_file, TTS_RATE, max_retries=2)

            if success:
                seg_audio = AudioSegment.from_file(tmp_file)
                duration_sec = len(seg_audio) / 1000.0
            else:
                # 合成失败兜底：用静音占位，避免整段视频生成失败
                print(f"[TTS 警告] 第 {idx+1} 句合成失败，用静音占位: {text[:30]}...")
                # 按字数估算时长（每秒约 4-5 个中文字）
                est_duration = max(1.0, len(text) / 4.5)
                seg_audio = AudioSegment.silent(duration=int(est_duration * 1000))
                duration_sec = est_duration

            start = cursor
            end = cursor + duration_sec
            cursor = end

            segments.append({
                "speaker": item["speaker"],
                "text": item["text"],
                "start": round(start, 3),
                "end": round(end, 3),
            })
            combined += seg_audio

        combined.export(audio_path, format="mp3", bitrate="192k")

        srt_segments = [(s["start"], s["end"], s["text"]) for s in segments]
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(_build_srt(srt_segments))
    finally:
        for fname in os.listdir(tmp_dir):
            os.remove(os.path.join(tmp_dir, fname))
        os.rmdir(tmp_dir)

    return audio_path, srt_path, segments
