#!/usr/bin/env python3
"""批处理：把开场动画与 backend/output 下每个测试视频拼成完整成片。

对每段测试视频：
  1. 自动检测并跳过视频自带的旧片头（logo/卡片横移）
  2. 从正式内容起点抽一帧 -> 作为开场放大转场的落点（保证无缝衔接）
  3. 渲染专属 opening_<id>.mp4（内容落点 = 正式内容首帧）
  4. ffmpeg 拼接 opening + 测试视频（从正式内容起点切） -> final/<id>.mp4

用法:
  python3 batch_render.py            # 处理全部
  python3 batch_render.py --limit 3  # 只处理前 3 个（调试）
"""
import argparse
import base64
import json
import os
import subprocess
import sys

ROOT = "/Users/wang/Documents/POC/broadcast/remotion-opening"
sys.path.insert(0, ROOT)
from detect_content_start import detect

NODE_BIN = "/Users/wang/.workbuddy/binaries/node/versions/22.22.2/bin"
OUTPUT_DIR = "/Users/wang/Documents/POC/broadcast/backend/output"
FINAL_DIR = os.path.join(ROOT, "final")
FRAMES_DIR = "/tmp/opening_frames"
FFMPEG = "/opt/homebrew/bin/ffmpeg"
FFPROBE = "/opt/homebrew/bin/ffprobe"
PROPS_TMPL = os.path.join(ROOT, "props.json")
# 固定开场音效：横移 whoosh + 选中 chime + 揭晓 swell（8s 立体声，自动叠到开场）
SFX = os.path.join(ROOT, "public/sfx/opening_bg.mp3")

OPENING_DUR = 8.0  # 240 帧 @30fps


def run(cmd, **kw):
    kw.setdefault("stdout", subprocess.DEVNULL)
    kw.setdefault("stderr", subprocess.DEVNULL)
    kw.setdefault("text", True)
    return subprocess.run(cmd, **kw)


def gen_tts(text, out_mp3, voice="zh-CN-YunxiNeural"):
    """生成开场白语音。优先 edge-tts（微软神经网络嗓），失败回退 macOS say。"""
    # 1) edge-tts（最自然，需要网络）
    try:
        import asyncio
        import edge_tts

        async def _r():
            await edge_tts.Communicate(text=text, voice=voice).save(out_mp3)

        asyncio.run(_r())
        if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 0:
            return True
    except Exception as e:
        print(f"   (edge-tts 失败: {e}，回退 say)", flush=True)

    # 2) macOS say 回退（离线，机器人嗓但可用）
    aiff = out_mp3.rsplit(".", 1)[0] + ".aiff"
    r = run(["say", "-v", "Eddy (中文（中国大陆）)", "-o", aiff, text])
    if r.returncode == 0 and os.path.exists(aiff):
        rr = run([FFMPEG, "-y", "-i", aiff, out_mp3])
        try:
            os.remove(aiff)
        except OSError:
            pass
        if rr.returncode == 0 and os.path.exists(out_mp3):
            return True
    return False


def dur_sec(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries",
                        "format=duration", "-of",
                        "default=nw=1:nk=1", path],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def fps_of(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=r_frame_rate", "-of",
                        "default=nw=1:nk=1", path],
                       capture_output=True, text=True)
    s = r.stdout.strip()
    if "/" in s:
        try:
            a, b = s.split("/")
            return float(a) / float(b) if float(b) else 30.0
        except ValueError:
            return 30.0
    try:
        return float(s) if s else 30.0
    except ValueError:
        return 30.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--id", type=str, default="",
                    help="只处理指定 vid_id（调试单个视频）")
    ap.add_argument("--props", type=str, default="",
                    help="指定 props.json 路径（页面传入的真实主题数据），覆盖模板")
    args = ap.parse_args()

    os.makedirs(FINAL_DIR, exist_ok=True)
    os.makedirs(FRAMES_DIR, exist_ok=True)

    # 读取模板 props（或用页面传入的真实主题数据）
    props_path = args.props if args.props else PROPS_TMPL
    with open(props_path, "r", encoding="utf-8") as f:
        base_props = json.load(f)

    videos = sorted(
        d for d in (os.path.join(OUTPUT_DIR, name, "output.mp4")
                    for name in os.listdir(OUTPUT_DIR))
        if os.path.isfile(d)
    )
    if args.id:
        videos = [v for v in videos if os.path.basename(os.path.dirname(v)) == args.id]
        if not videos:
            print(f"! 找不到 id={args.id} 的测试视频")
            return
    if args.limit:
        videos = videos[: args.limit]

    total = len(videos)
    print(f"== 共 {total} 个测试视频待处理 ==")
    done = 0
    failed = []

    env = {**os.environ, "PATH": NODE_BIN + os.pathsep + os.environ.get("PATH", "")}

    for idx, vid in enumerate(videos, 1):
        vid_id = os.path.basename(os.path.dirname(vid))
        print(f"[{idx}/{total}] {vid_id} ...", flush=True)

        # 0) 检测旧片头结束点（秒），0 表示没有旧片头
        try:
            content_start = detect(vid)
        except Exception as e:
            print(f"   ! 检测内容起点失败: {e}，使用 0s", flush=True)
            content_start = 0.0
        print(f"   正式内容起点: {content_start:.2f}s", flush=True)

        # 1) 从正式内容起点抽一帧作为转场落点
        frame = os.path.join(FRAMES_DIR, f"{vid_id}.jpg")
        ss_args = ["-ss", str(content_start)] if content_start > 0 else []
        r = run([FFMPEG, "-y"] + ss_args + ["-i", vid, "-frames:v", "1", frame],
                stderr=subprocess.DEVNULL)
        if r.returncode != 0 or not os.path.exists(frame):
            print(f"   ! 抽帧失败，跳过", flush=True)
            failed.append(vid_id)
            continue

        # 2) 写专属 props（contentImage = 正式内容首帧 base64）
        with open(frame, "rb") as fb:
            b64 = base64.b64encode(fb.read()).decode("ascii")
        props = dict(base_props)
        props["contentImage"] = "data:image/jpeg;base64," + b64
        ppath = os.path.join(FRAMES_DIR, f"props_{vid_id}.json")
        with open(ppath, "w", encoding="utf-8") as f:
            json.dump(props, f, ensure_ascii=False)

        # 2.5) 固定开场白语音文案：topicLinePrefix + 今日话题
        prefix = props.get("topicLinePrefix") or "今天要分享的话题是"
        covers = props.get("covers", [])
        today_index = int(props.get("todayIndex", 0) or 0)
        topic = props.get("todayTopic") or (covers[today_index].get("title") if today_index < len(covers) else "")
        announce_text = f"{prefix}，{topic}" if topic else prefix
        # 语音音色可由页面指定（voice 字段），缺省男声 YunxiNeural
        voice = props.get("voice") or "zh-CN-YunxiNeural"
        print(f"   开场白语音: {announce_text}  [{voice}]", flush=True)

        opening = os.path.join(FRAMES_DIR, f"opening_{vid_id}.mp4")
        r = run([os.path.join(NODE_BIN, "npx"), "remotion", "render",
                 "OpeningAnimation", opening, "--props", ppath],
                cwd=ROOT, env=env, stderr=subprocess.DEVNULL)
        if r.returncode != 0 or not os.path.exists(opening):
            print(f"   ! Remotion 渲染失败，跳过", flush=True)
            failed.append(vid_id)
            continue

        # 3) 固定开场白语音 + 背景音效，叠到开场（开场本身无音轨）
        opening_for_concat = opening
        opening_audio = os.path.join(FRAMES_DIR, f"opening_a_{vid_id}.mp4")
        tts_mp3 = os.path.join(FRAMES_DIR, f"tts_{vid_id}.mp3")

        # 3.1) 生成开场白 TTS（念「今天要分享的话题是 xxx」）
        tts_ok = gen_tts(announce_text, tts_mp3, voice=voice)
        if not tts_ok:
            print("   ! TTS 生成失败，仅叠加音效", flush=True)

        # 3.2) 混音：音效(0s 起, 压低) + TTS(延迟到字幕浮现处)
        #      字幕可见窗口约 1.0s~5.0s，按 TTS 时长居中落位
        if tts_ok and os.path.exists(SFX):
            tts_dur = dur_sec(tts_mp3)
            # 落在 [1.0s, 5.0s] 窗口中部
            delay_ms = int(max(500, min(4000,
                            1000 + (5000 - 1000 - tts_dur * 1000) / 2)))
            filt = (
                "[1:a]aformat=fltp,volume=0.45[sfx];"
                f"[2:a]aformat=fltp,adelay={delay_ms}|{delay_ms}[tts];"
                "[sfx][tts]amix=inputs=2:duration=first:dropout_transition=2[aud]"
            )
            r = run([FFMPEG, "-y", "-i", opening, "-i", SFX, "-i", tts_mp3,
                     "-filter_complex", filt,
                     "-map", "0:v:0", "-map", "[aud]",
                     "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                     "-shortest", opening_audio],
                    stderr=subprocess.DEVNULL)
            if r.returncode == 0 and os.path.exists(opening_audio):
                opening_for_concat = opening_audio
                print(f"   ✓ 语音+音效混流 (delay={delay_ms}ms)", flush=True)
            else:
                print("   ! 混流失败，回退仅音效", flush=True)
                opening_audio2 = os.path.join(FRAMES_DIR, f"opening_s_{vid_id}.mp4")
                r2 = run([FFMPEG, "-y", "-i", opening, "-i", SFX,
                          "-map", "0:v:0", "-map", "1:a:0",
                          "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                          "-shortest", opening_audio2])
                if r2.returncode == 0 and os.path.exists(opening_audio2):
                    opening_for_concat = opening_audio2
        elif os.path.exists(SFX):
            # 无 TTS，仅叠音效
            r = run([FFMPEG, "-y", "-i", opening, "-i", SFX,
                     "-map", "0:v:0", "-map", "1:a:0",
                     "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                     "-shortest", opening_audio],
                    stderr=subprocess.DEVNULL)
            if r.returncode == 0 and os.path.exists(opening_audio):
                opening_for_concat = opening_audio

        # 4) 拼接：开场(含音效) + 正片（从 content_start 切掉旧片头，保留原音频）
        final = os.path.join(FINAL_DIR, f"{vid_id}.mp4")
        filt = (
            f"[0:v]fps=30,scale=1080:1920,format=yuv420p,setsar=1[v0];"
            f"[1:v]fps=30,scale=1080:1920,format=yuv420p,setsar=1[v1];"
            f"[0:a]aresample=44100,loudnorm=I=-16:TP=-1.5:LRA=11[a0];"
            f"[1:a]aresample=44100,loudnorm=I=-16:TP=-1.5:LRA=11[a1];"
            f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[vout][aout]"
        )
        input_args = [FFMPEG, "-y", "-i", opening_for_concat]
        if content_start > 0:
            input_args += ["-ss", str(content_start), "-i", vid]
        else:
            input_args += ["-i", vid]
        r = run(input_args + [
                 "-filter_complex", filt,
                 "-map", "[vout]", "-map", "[aout]",
                 "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
                 "-c:a", "aac", "-b:a", "128k", final],
                stderr=subprocess.DEVNULL)
        if r.returncode != 0 or not os.path.exists(final):
            print(f"   ! 拼接失败，跳过", flush=True)
            failed.append(vid_id)
            continue

        # 清理中间文件
        for tmp in (opening, opening_audio, tts_mp3, ppath):
            try:
                os.remove(tmp)
            except OSError:
                pass

        done += 1
        print(f"   ✓ -> final/{vid_id}.mp4", flush=True)

    print(f"== 完成：成功 {done}/{total}，失败 {len(failed)} ==")
    if failed:
        print("失败列表: " + ", ".join(failed))


if __name__ == "__main__":
    main()
