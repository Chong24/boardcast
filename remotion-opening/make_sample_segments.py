"""生成「固定首页 + 播客字幕切换」样例：
1) 定义播客字幕段（文本）
2) 逐句用微软男声 TTS 生成，拼接成一段音频，并算出每句 start/end
3) 写出 props_seg.json（含 segments + durationInFrames）
4) 调用 Remotion 渲染静音视频，再混流 TTS 音频
"""
import asyncio
import base64 as _b64
import json
import os
import subprocess
import sys

import edge_tts

ROOT = os.path.dirname(os.path.abspath(__file__))
FRAMES_DIR = os.path.join(ROOT, "frames")
os.makedirs(FRAMES_DIR, exist_ok=True)

VOICE = "zh-CN-YunxiNeural"  # 男声，与正片一致
FPS = 30
GAP = 0.35  # 句间留白（秒）

# 样例播客字幕（主题：AI 会不会抢走我的工作）
SEG_TEXTS = [
    ("先别划走，今天咱们聊一个扎心的问题", True),
    ("AI 会不会抢走我的工作", False),
    ("其实真正危险的，不是 AI 本身", False),
    ("而是那些先学会用 AI 的人", False),
    ("未来的职场，拼的不是谁更努力", False),
    ("而是谁更会把 AI 当同事", False),
    ("普通人最稳的活法，是让自己变得不好替代", False),
    ("这期视频，我尽量说点大实话", False),
]


async def tts_one(text, out_path):
    comm = edge_tts.Communicate(text=text, voice=VOICE)
    await comm.save(out_path)


def dur(path):
    r = subprocess.run(
        ["/opt/homebrew/bin/ffprobe", "-v", "error",
         "-show_entries", "format=duration", "-of",
         "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True,
    )
    return float(r.stdout.strip())


def extract_first_frame_b64(video_path: str) -> str:
    """抽取视频首帧并转为 base64 jpeg data URI。"""
    frame_path = os.path.join(FRAMES_DIR, "content_frame.jpg")
    subprocess.run(
        ["/opt/homebrew/bin/ffmpeg", "-y", "-ss", "0", "-i", video_path,
         "-frames:v", "1", "-q:v", "2", "-vf", "scale=960:-1",
         frame_path],
        capture_output=True, text=True,
    )
    with open(frame_path, "rb") as f:
        data = f.read()
    if not data:
        return ""
    return "data:image/jpeg;base64," + _b64.b64encode(data).decode("ascii")


def main():
    base = json.load(open(os.path.join(ROOT, "props.json"), encoding="utf-8"))

    # 逐句生成 TTS
    parts = []
    for i, (txt, is_hook) in enumerate(SEG_TEXTS):
        p = os.path.join(FRAMES_DIR, f"seg_{i}.mp3")
        asyncio.run(tts_one(txt, p))
        parts.append((p, txt, is_hook))

    # 计算每句 start/end（含句间留白）
    segments = []
    cursor = 0.0
    concat_list = os.path.join(FRAMES_DIR, "concat.txt")
    with open(concat_list, "w") as f:
        for p, txt, is_hook in parts:
            d = dur(p)
            segments.append({
                "text": txt,
                "start": round(cursor, 2),
                "end": round(cursor + d, 2),
                "hook": is_hook,
            })
            f.write(f"file '{os.path.abspath(p)}'\n")
            # 句间静音
            silence = os.path.join(FRAMES_DIR, f"sil_{i}.mp3")
            subprocess.run(
                ["/opt/homebrew/bin/ffmpeg", "-y", "-f", "lavfi",
                 "-i", f"anullsrc=r=44100:cl=mono:d={GAP}", silence],
                capture_output=True, text=True,
            )
            f.write(f"file '{os.path.abspath(silence)}'\n")
            cursor += d + GAP

    total = cursor

    # 为样例填充一个横屏内容图（取测试视频首帧）
    test_video = "/Users/wang/Documents/POC/broadcast/backend/output/22cfb62dbbaa/output.mp4"
    if os.path.exists(test_video):
        content_b64 = extract_first_frame_b64(test_video)
        if content_b64:
            base["contentImage"] = content_b64

    base["segments"] = segments
    base["durationInFrames"] = int(total * FPS) + FPS  # 末尾留 1s
    # 保留这些字段；没有 contentImage 时横屏区会显示本期封面占位
    for k in ["topicLinePrefix", "openingLine"]:
        base.pop(k, None)

    props_path = os.path.join(ROOT, "props_seg.json")
    json.dump(base, open(props_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    # 拼接 TTS 音频
    audio_path = os.path.join(FRAMES_DIR, "sample_audio.mp3")
    subprocess.run(
        ["/opt/homebrew/bin/ffmpeg", "-y", "-f", "concat", "-safe", "0",
         "-i", concat_list, "-c", "copy", audio_path],
        capture_output=True, text=True,
    )

    print(f"segments={len(segments)} total={total:.2f}s audio={audio_path}")

    # Remotion 渲染静音视频
    silent = os.path.join(ROOT, "out", "sample-seg-silent.mp4")
    r = subprocess.run(
        ["npx", "remotion", "render", "OpeningAnimation", silent,
         "--props", props_path],
        cwd=ROOT, capture_output=True, text=True,
        env={**os.environ, "PATH":
             "/Users/wang/.workbuddy/binaries/node/versions/22.22.2/bin:"
             + os.environ.get("PATH", "")},
    )
    if r.returncode != 0:
        print("RENDER FAIL", r.stderr[-2000:])
        sys.exit(1)

    # 混流音频
    out = os.path.join(ROOT, "final", "sample-opening.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    m = subprocess.run(
        ["/opt/homebrew/bin/ffmpeg", "-y", "-i", silent, "-i", audio_path,
         "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
         "-b:a", "128k", "-shortest", out],
        capture_output=True, text=True,
    )
    if m.returncode != 0:
        print("MUX FAIL", m.stderr[-2000:])
        sys.exit(1)

    print(f"DONE -> {out}")


if __name__ == "__main__":
    main()
