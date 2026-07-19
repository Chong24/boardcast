"""TTS 引擎：用 edge-tts 生成男女双声轨，拼接为完整音频并输出 SRT 字幕。"""
import logging
import os
import re
import tempfile
import time
from typing import List, Tuple

import edge_tts
from pydub import AudioSegment

_FFMPEG_PATH = "/opt/homebrew/bin/ffmpeg"
_FFPROBE_PATH = "/opt/homebrew/bin/ffprobe"
if os.path.exists(_FFMPEG_PATH):
    AudioSegment.converter = _FFMPEG_PATH
if os.path.exists(_FFPROBE_PATH):
    _homebrew_bin = os.path.dirname(_FFPROBE_PATH)
    if _homebrew_bin not in os.environ.get("PATH", ""):
        os.environ["PATH"] = _homebrew_bin + ":" + os.environ.get("PATH", "")

MALE_VOICE = "zh-CN-YunxiNeural"
FEMALE_VOICE = "zh-CN-XiaoxiaoNeural"
TTS_RATE = "+15%"

REQUEST_DELAY = 0.5
MAX_RETRIES = 4
INITIAL_RETRY_DELAY = 1.0

logger = logging.getLogger(__name__)


def _format_srt_time(seconds: float) -> str:
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _build_srt(segments: List[Tuple[float, float, str]]) -> str:
    lines = []
    for idx, (start, end, text) in enumerate(segments, 1):
        lines.append(str(idx))
        lines.append(f"{_format_srt_time(start)} --> {_format_srt_time(end)}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines)


def _is_audio_silent(file_path: str, threshold_db: float = -40.0) -> bool:
    try:
        audio = AudioSegment.from_file(file_path)
        if len(audio) == 0:
            return True
        loudness = audio.dBFS
        if loudness is None:
            return True
        return loudness < threshold_db
    except Exception as e:
        logger.warning(f"检测静音失败: {e}")
        return True


async def _synthesize_one_with_retry(text: str, voice: str, out_path: str, rate: str = "+0%") -> bool:
    import asyncio
    
    for attempt in range(MAX_RETRIES):
        try:
            if os.path.exists(out_path):
                os.remove(out_path)
            
            if attempt > 0:
                delay = INITIAL_RETRY_DELAY * (2 ** (attempt - 1))
                logger.info(f"TTS 重试第 {attempt+1} 次，等待 {delay:.1f}s: {text[:30]}...")
                await asyncio.sleep(delay)
            
            communicate = edge_tts.Communicate(text, voice, rate=rate)
            await communicate.save(out_path)
            
            if os.path.exists(out_path) and os.path.getsize(out_path) > 100:
                if _is_audio_silent(out_path):
                    logger.warning(f"TTS 合成结果为静音，将重试: {text[:30]}...")
                    if attempt == MAX_RETRIES - 1:
                        return False
                    continue
                return True
            
            logger.warning(f"TTS 生成文件无效，将重试: {text[:30]}...")
        except Exception as e:
            logger.warning(f"TTS 第 {attempt+1} 次失败: {e}，文本: {text[:30]}...")
            if attempt == MAX_RETRIES - 1:
                return False
    
    return False


async def _synthesize_all_async(script: List[dict], tmp_dir: str) -> List[dict]:
    """异步批量合成所有句子，返回每个句子的结果。"""
    import asyncio
    
    results = []
    
    for idx, item in enumerate(script):
        text = item["text"].strip()
        speaker = item["speaker"]
        
        if idx > 0:
            await asyncio.sleep(REQUEST_DELAY)
        
        if not text or not re.search(r'[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af\w]', text):
            logger.info(f"跳过空文本或标点文本 ({idx+1}/{len(script)})")
            results.append({
                "success": True,
                "is_silent": True,
                "speaker": speaker,
                "text": text,
                "path": None,
                "duration": 0.5,
            })
            continue
        
        voice = MALE_VOICE if speaker == "A" else FEMALE_VOICE
        tmp_file = os.path.join(tmp_dir, f"seg_{idx:03d}.mp3")
        
        start_time = time.time()
        success = await _synthesize_one_with_retry(text, voice, tmp_file, TTS_RATE)
        elapsed = time.time() - start_time
        
        if success:
            try:
                seg_audio = AudioSegment.from_file(tmp_file)
                duration = len(seg_audio) / 1000.0
                logger.info(f"TTS 成功 ({idx+1}/{len(script)})，时长 {duration:.2f}s，耗时 {elapsed:.2f}s: {text[:30]}...")
                results.append({
                    "success": True,
                    "is_silent": False,
                    "speaker": speaker,
                    "text": text,
                    "path": tmp_file,
                    "duration": duration,
                })
            except Exception as e:
                logger.error(f"TTS 成功但读取音频失败: {e}")
                results.append({
                    "success": False,
                    "is_silent": False,
                    "speaker": speaker,
                    "text": text,
                    "path": None,
                    "duration": max(1.0, len(text) / 4.5),
                })
        else:
            logger.error(f"TTS 失败 ({idx+1}/{len(script)})，用静音占位: {text[:30]}...")
            results.append({
                "success": False,
                "is_silent": False,
                "speaker": speaker,
                "text": text,
                "path": None,
                "duration": max(1.0, len(text) / 4.5),
            })
    
    return results


def synthesize(script: List[dict], output_dir: str) -> Tuple[str, str, List[dict]]:
    """将对话文稿合成为完整音频 + SRT 字幕。"""
    import asyncio
    
    audio_path = os.path.join(output_dir, "audio.mp3")
    srt_path = os.path.join(output_dir, "subtitle.srt")
    
    tmp_dir = tempfile.mkdtemp(prefix="tts_")
    segments: List[dict] = []
    combined = AudioSegment.empty()
    cursor = 0.0
    
    try:
        results = asyncio.run(_synthesize_all_async(script, tmp_dir))
        
        for idx, result in enumerate(results):
            speaker = result["speaker"]
            text = result["text"]
            
            if result["is_silent"]:
                seg_audio = AudioSegment.silent(duration=500)
                duration_sec = 0.5
            elif result["success"] and result["path"]:
                seg_audio = AudioSegment.from_file(result["path"])
                duration_sec = result["duration"]
            else:
                duration_sec = result["duration"]
                seg_audio = AudioSegment.silent(duration=int(duration_sec * 1000))
            
            start = cursor
            end = cursor + duration_sec
            cursor = end
            
            segments.append({
                "speaker": speaker,
                "text": text,
                "start": round(start, 3),
                "end": round(end, 3),
            })
            combined += seg_audio
            
            gap = AudioSegment.silent(duration=150)
            combined += gap
            cursor += 0.15
        
        combined.export(audio_path, format="mp3", bitrate="192k")
        logger.info(f"音频合成完成，共 {len(segments)} 段，总时长 {cursor:.2f}s")
        
        srt_segments = [(s["start"], s["end"], s["text"]) for s in segments]
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(_build_srt(srt_segments))
    finally:
        try:
            for fname in os.listdir(tmp_dir):
                os.remove(os.path.join(tmp_dir, fname))
            os.rmdir(tmp_dir)
        except Exception:
            pass
    
    return audio_path, srt_path, segments