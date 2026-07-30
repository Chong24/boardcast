# 播客文稿：开源抓取 / 生成 Skill 调研

> 目标：为「个人成长 / 认知觉醒」播客第一期找内容来源方案
> 调研日期：2026-07-30
> 场景：本项目用 Remotion 生成横屏播客视频（`BroadcastLandscape` 组件吃 `segments`：{text,start,end,hook?}）

---

## 一、能抓取「小宇宙 / 喜马拉雅」文稿的开源方案

| 名称 | 形态 | 平台 | 转写方式 | 是否 Agent Skill | 链接 | 亮点 / 注意 |
|---|---|---|---|---|---|---|
| **qiaomu-anything-to-notebooklm** | Claude Code Skill (MIT, ★1k+) | 小宇宙 / 喜马拉雅 / B站 / 公众号 / 网页 / PDF 等 | 经「Get笔记 API」拿**完整转写文本(带时间戳)**，再丢给 NotebookLM 生成播客/PPT/导图 | ✅ 是 | github.com/joeseesun/qiaomu-anything-to-notebooklm | 抓取+生成一体；支持 300+ 付费墙绕过；需配 Get笔记 API Key + NotebookLM 登录 |
| **Chubby Skills** | Skill 集合 (可 `bash setup.sh` 安装) | 小宇宙 / 喜马拉雅 | ffmpeg 下载 + **faster-whisper 本地转录** → Markdown | ✅ 是 | gitee.com/chubbyguan/chubbyskills | 含 `podcast-transcribe`；纯本地、无需 API、隐私友好；长音频较慢 |
| **xyz-dl** | CLI 工具 (Python/uv) | 小宇宙 | 下载音频 + **Show Notes 文字**（非逐字稿） | ❌ 独立应用 | github.com/slarkio/xyz-dl | 一条命令 `xyz-dl <id> --mode md` 拿文字稿；适合拿简介/提纲 |
| **xiaoyuzhou-podcast** | OpenClaw Skill | 小宇宙 | RSS → 临时音频 → faster-whisper 本地转录 → 结构化总结 | ✅ 是(OpenClaw) | github.com/rrrrrredy/xiaoyuzhou-podcast | RSS 管线不依赖 SPA 渲染；需代理拿 RSS/音频 |
| **PodGist** | 完整 Web 应用 (React+FastAPI) | 小宇宙 / 喜马拉雅 / Apple / 网易云 / B站 | 阿里云 DashScope ASR 转录 + 通义千问摘要 | ❌ 独立应用 | github.com/TobyKSKGD/PodGist | 带 UI、时间轴、RAG 对话；需 DashScope API Key |
| PTT-Cpu- / link2asr / Xiaoyuzhou-FM-Podcast-tool / limboinf-xiaoyuzhoufm | 独立 Python/桌面/Streamlit 应用 | 小宇宙为主 | Whisper / faster-whisper | ❌ | 各 GitHub | 偏自用工具，重复度高，不推荐优先 |

**结论**：想要「小宇宙/喜马拉雅 → 逐字稿」最省事的是 **qiaomu（Get笔记 API 直出带时间戳转写）**；想要**纯本地零 API**就选 **Chubby Skills 的 podcast-transcribe**。

---

## 二、能直接「生成播客文稿 / 音频」的方案

| 方案 | 形态 | 说明 | 适合你的点 |
|---|---|---|---|
| **NotebookLM（官方）** | 谷歌产品 | 把文档/笔记转**双人对话播客音频**；系统提示词已被逆向（@dotey），有成熟中文提示词 | 把你的提纲/素材喂进去直接出音频；**需翻墙** |
| **Ai好记** | 国内在线平替 | 直连、支持小宇宙/喜马拉雅/B站/抖音等国内平台音视频 → 笔记/导图/播客 | 免翻墙；适合不想折腾部署 |
| **qiaomu skill** | Skill | 任意内容(文章/书/网页) → NotebookLM 生成播客 mp3 | 抓取+生成一体，自动化最强 |
| **「分段录音」Prompt** | 提示词 | 让 AI 写口播稿，自动标**情绪点 / 重入提示 / 剪辑路线图 / 段落时长** | 最贴合你「自己录口播」的流程，可直接用于第一期 |
| **NotebookLM 双人对话提示词** | 提示词 | 立「引导者+分析者」人设，把书面材料转引人入胜的对话脚本 | 想做对谈感节目可用 |

> 参考提示词来源：腾讯云开发者《小白也能做播客：分段录音 Prompt》；gongjiyun《AI 播客提示词工程》；Hackernoon《podcast idea → script》。

---

## 三、对你这个项目的落地建议

1. **第一期是个人成长/认知觉醒原创内容 → 走「生成」路线，不要直接搬运他人文稿**（版权风险，且和你的频道调性不符）。抓取类工具用作**研究爆款结构** + **自己录音后转写做字幕**。
2. **最顺的管线**：用「分段录音 Prompt」让我（WorkBuddy）直接写出第一期口播稿 → 你录音 → 用 Chubby Skills / qiaomu 转写成带时间戳文稿 → 映射成 `segments` → Remotion 出横屏视频（标题、波形、大字幕自动套 `BroadcastLandscape`）。
3. **WorkBuddy 市场现状**：当前未找到 WorkBuddy 原生播客 skill；上面多为 Claude Code / OpenClaw skill 或独立应用。qiaomu、Chubby Skills 的 SKILL.md 结构清晰，**可迁移为 `~/.workbuddy/skills/` 下的 WorkBuddy skill**（我会做安全审计后改造）。

---

## 四、可选的下一步（你定）

- A. 我直接用「分段录音 Prompt」帮你写**第一期口播稿**（个人成长/认知觉醒主题，含情绪点/时长/重入提示），并输出成 Remotion `segments` JSON。
- B. 我把 **qiaomu** 或 **Chubby Skills** 改造/安装成 WorkBuddy skill，让你以后一句话抓小宇宙/喜马拉雅转写。
- C. 只做研究，暂不落地，先收藏本报告。
