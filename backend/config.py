"""全局配置：从 .env 读取 LLM 与服务参数。"""
import os
from dotenv import load_dotenv

# 确保 Homebrew 安装的 ffmpeg/ffprobe 可被找到
_HOMEBREW_BIN = "/opt/homebrew/bin"
if _HOMEBREW_BIN not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _HOMEBREW_BIN + os.pathsep + os.environ.get("PATH", "")

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")

PORT = int(os.getenv("PORT", "8000"))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
TEMPLATES_DIR = os.path.join(ASSETS_DIR, "templates")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

# 横屏播客视频（1920×1080），与 Remotion BroadcastLandscape 一致
VIDEO_WIDTH = 1920
VIDEO_HEIGHT = 1080
COVER_HEIGHT = 1080
