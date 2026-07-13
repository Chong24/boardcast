# 自媒体博主视频生成器

输入主题，一键生成两人对话体视频：LLM 生成文稿 → Edge TTS 男女双声轨 → 模板化封面 → FFmpeg 合成竖屏视频。

## 功能特性

- **对话体文稿**：调用 OpenAI 兼容 LLM，生成两个专家一问一答的对话内容
- **双声轨配音**：Edge TTS 男声（zh-CN-YunjianNeural）+ 女声（zh-CN-XiaoxiaoNeural），免费
- **模板化封面**：Pillow 渐变背景 + 自动换行标题，3 套预设模板
- **竖屏视频**：1080x1920，上部封面 + 下部字幕 + 底部进度条
- **在线编辑**：生成后可修改文稿文本，重新合成配音和视频

## 目录结构

```
broadcast/
├── backend/                # FastAPI 后端
│   ├── main.py             # 应用入口
│   ├── config.py           # 配置读取
│   ├── api/                # 路由与数据模型
│   ├── services/           # 核心服务模块
│   │   ├── script_generator.py   # 文稿生成
│   │   ├── tts_engine.py         # TTS 双声轨
│   │   ├── cover_maker.py        # 封面 + 字幕图渲染
│   │   └── video_composer.py     # FFmpeg 视频合成
│   ├── assets/             # 模板与字体
│   ├── output/             # 生成产物
│   └── .env.example        # 环境变量模板
├── frontend/               # React + Vite 前端
│   └── src/
│       ├── App.tsx         # 单页主布局
│       └── components/     # 输入、文稿编辑、预览组件
└── README.md
```

## 快速开始

### 1. 环境准备

**系统依赖**：
- Python 3.9+
- Node.js 18+
- FFmpeg（含 ffprobe）

```bash
# macOS 安装 FFmpeg
brew install ffmpeg
```

**Python 依赖**：
```bash
cd backend
pip install -r requirements.txt
```

**前端依赖**：
```bash
cd frontend
npm install
```

### 2. 配置 LLM API Key

```bash
cd backend
cp .env.example .env
```

编辑 `.env`，填入兼容 OpenAI 接口的配置：

```env
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_API_KEY=sk-your-api-key-here
LLM_MODEL=deepseek-chat
```

支持任何兼容 OpenAI Chat Completions 的服务：OpenAI、DeepSeek、通义千问、Kimi 等。

### 3. 启动服务

**后端**（终端 1）：
```bash
cd backend
python3 -m uvicorn main:app --reload --port 8000
```

**前端**（终端 2）：
```bash
cd frontend
npm run dev
```

浏览器访问 http://localhost:5173

### 4. 使用流程

1. 在顶部输入框输入博客主题（如「AI 如何改变内容创作」）
2. 选择封面模板（深蓝/暖橙/森林）
3. 点击「生成视频」，等待 1-2 分钟
4. 生成完成后：
   - 左侧：可编辑的对话文稿
   - 右侧：视频预览（可切换封面预览）
5. 修改文稿文本后，点击「重新合成视频」即可更新配音和视频

## API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 健康检查 |
| GET | `/api/templates` | 获取封面模板列表 |
| POST | `/api/generate` | 全流程生成（主题→文稿→TTS→封面→视频） |
| POST | `/api/regenerate` | 根据修改后的文稿重新合成音频和视频 |
| GET | `/api/output/{task_id}/{filename}` | 访问生成的文件 |

## 技术说明

- **字幕渲染**：由于 Homebrew 版 FFmpeg 未编译 libass，采用 Pillow 预生成字幕条 PNG + FFmpeg overlay 滤镜叠加的方案
- **音频拼接**：edge-tts 逐句生成，pydub 拼接为完整音轨，同步生成 SRT 字幕（时间戳精确到毫秒）
- **进度条**：FFmpeg drawbox 滤镜，宽度随时间线性增长
- **视频编码**：H.264 + AAC，30fps，faststart 优化 web 播放

## 常见问题

**Q: 生成失败提示 "未配置 LLM_API_KEY"**
A: 检查 `backend/.env` 是否正确填入了 API Key。

**Q: TTS 失败提示 "WSServerHandshakeError: 403"**
A: edge-tts 版本过旧，运行 `pip install --upgrade edge-tts`。

**Q: 视频合成失败提示 "Unknown filter 'subtitles'"**
A: FFmpeg 未编译 libass，本方案已用 overlay 替代，无需 libass。

**Q: pydub 警告 "Couldn't find ffmpeg"**
A: 确保 ffmpeg 在 PATH 中，或检查 `/opt/homebrew/bin/ffmpeg` 是否存在。
