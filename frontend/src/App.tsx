import { useEffect, useState } from 'react';
import { ScriptEditor } from './components/ScriptEditor';
import { PreviewPanel } from './components/PreviewPanel';
import {
  generateVideo,
  generateDemoVideo,
  regenerateVideo,
  selectTopic,
} from './api/client';
import type {
  DialogueItem,
  GenerateResponse,
} from './types';

type Phase = 'idle' | 'generating' | 'done' | 'error';

export default function App() {
  const [topic, setTopic] = useState('');
  const [episodeNumber, setEpisodeNumber] = useState<number | ''>('');
  const [phase, setPhase] = useState<Phase>('idle');
  const [error, setError] = useState('');
  const [result, setResult] = useState<GenerateResponse | null>(null);
  const [regenerating, setRegenerating] = useState(false);
  const [customScriptText, setCustomScriptText] = useState('');
  const [customScript, setCustomScript] = useState<DialogueItem[] | null>(null);
  const [selectingTopic, setSelectingTopic] = useState(false);
  const [selectedTopicInfo, setSelectedTopicInfo] = useState<{ title: string; reason: string; angle: string } | null>(null);

  /** 将大段文本拆分为字幕友好的短句（按标点断句 + 字数控制），全部用男声，去除末尾标点 */
  const splitForSubtitles = (text: string): DialogueItem[] => {
    const cleaned = text
      .replace(/\r\n/g, '\n')
      .replace(/[ \t]+/g, ' ')
      .trim();
    if (!cleaned) return [];

    // 去除末尾标点的辅助函数
    const stripTrailingPunct = (s: string): string =>
      s.replace(/[。！？；!?;，,、]+$/, '').trim();

    // 按中英文句末标点分割：。！？；!?;
    const sentences = cleaned.split(/(?<=[。！？；!?;])\s*/).filter(s => s.trim());

    const result: DialogueItem[] = [];

    for (const raw of sentences) {
      const trimmed = stripTrailingPunct(raw.trim());
      if (!trimmed) continue;

      // 单句过长（>35字）按逗号/分号二次拆分
      if (trimmed.length > 35) {
        const subParts = trimmed.split(/(?<=[，,、；;])\s*/).filter(s => s.trim());
        for (const sub of subParts) {
          const s = stripTrailingPunct(sub.trim());
          if (!s) continue;
          // 二次拆后仍超长则强制截断（保留整句不截断词）
          if (s.length > 40) {
            // 按每段最多 20 字截断
            for (let i = 0; i < s.length; i += 20) {
              const chunk = s.slice(i, i + 20).trim();
              if (chunk) {
                result.push({ speaker: 'A', text: chunk });
              }
            }
          } else {
            result.push({ speaker: 'A', text: s });
          }
        }
      } else {
        result.push({ speaker: 'A', text: trimmed });
      }
    }

    return result;
  };

  const handleCustomScriptConfirm = () => {
    if (!customScriptText.trim()) return;
    const segments = splitForSubtitles(customScriptText);
    if (segments.length === 0) {
      alert('未能识别有效文本内容');
      return;
    }
    // 先清除旧的草稿数据，确保 ScriptEditor 使用新拆分的内容
    localStorage.removeItem('script_draft');
    setCustomScript(segments);
    localStorage.setItem('script_draft', JSON.stringify(segments));
  };

  const clearCustomScript = () => {
    setCustomScriptText('');
    setCustomScript(null);
  };

  useEffect(() => {
    // 从本地存储恢复上次生成的结果
    const saved = localStorage.getItem('last_video_result');
    if (saved) {
      try {
        const data = JSON.parse(saved);
        
        // 优先使用 script_draft 中的文稿（用户编辑过的）
        const draft = localStorage.getItem('script_draft');
        if (draft) {
          try {
            const draftData = JSON.parse(draft);
            if (draftData && Array.isArray(draftData) && draftData.length > 0) {
              data.script = draftData;
            }
          } catch {
            // 解析失败就忽略
          }
        }
        
        setResult(data);
        setPhase('done');
        setTopic(data.topic || '');
      } catch {
        // 解析失败就忽略
      }
    }
  }, []);

  // 保存结果到本地存储
  useEffect(() => {
    if (result && phase === 'done') {
      localStorage.setItem('last_video_result', JSON.stringify(result));
    }
  }, [result, phase]);

  const handleGenerate = async () => {
    if (!topic.trim()) {
      setError('请输入博客主题');
      setPhase('error');
      return;
    }
    setPhase('generating');
    setError('');
    try {
      // 优先使用自定义文稿（用户粘贴拆分的），否则由后端 LLM 生成
      const scriptPayload = customScript || undefined;
      const res = await generateVideo({
        topic: topic.trim(),
        episode_number: episodeNumber || undefined,
        script: scriptPayload,
      });
      localStorage.removeItem('script_draft');
      localStorage.removeItem('last_video_result');
      setResult(res);
      setPhase('done');
    } catch (e: any) {
      const msg = e?.response?.data?.detail || e?.message || '生成失败';
      setError(typeof msg === 'string' ? msg : JSON.stringify(msg));
      setPhase('error');
    }
  };

  const handleDemo = async () => {
    setPhase('generating');
    setError('');
    setTopic('AI 如何改变内容创作');
    try {
      const res = await generateDemoVideo(episodeNumber || undefined);
      localStorage.removeItem('script_draft');
      localStorage.removeItem('last_video_result');
      setResult(res);
      setPhase('done');
    } catch (e: any) {
      const msg = e?.response?.data?.detail || e?.message || '生成失败';
      setError(typeof msg === 'string' ? msg : JSON.stringify(msg));
      setPhase('error');
    }
  };

  const handleRegenerate = async (script: DialogueItem[]) => {
    if (!result) return;
    setRegenerating(true);
    setError('');
    try {
      const res = await regenerateVideo({ task_id: result.task_id, script, topic, episode_number: episodeNumber || undefined });
      setResult((prev) =>
        prev
          ? { ...prev, video_url: res.video_url, segments: res.segments, script, topic }
          : prev
      );
    } catch (e: any) {
      const msg = e?.response?.data?.detail || e?.message || '重新合成失败';
      setError(typeof msg === 'string' ? msg : JSON.stringify(msg));
    } finally {
      setRegenerating(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
      handleGenerate();
    }
  };

  const handleSelectTopic = async () => {
    setSelectingTopic(true);
    setError('');
    try {
      const res = await selectTopic();
      setTopic(res.title);
      setSelectedTopicInfo({
        title: res.title,
        reason: res.reason,
        angle: res.angle,
      });
    } catch (e: any) {
      const msg = e?.response?.data?.detail || e?.message || '选题失败';
      setError(typeof msg === 'string' ? msg : JSON.stringify(msg));
    } finally {
      setSelectingTopic(false);
    }
  };

  return (
    <div className="app">
      <div className="header">
        <h1>
          自媒体博主视频生成器
          <span className="badge">对话体 · 双声轨 · 竖屏</span>
        </h1>
        <div className="input-row">
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="输入博客主题，如「AI 如何改变内容创作」"
            disabled={phase === 'generating'}
          />
          <input
            type="number"
            value={episodeNumber}
            onChange={(e) => setEpisodeNumber(e.target.value ? Number(e.target.value) : '')}
            onKeyDown={handleKeyDown}
            placeholder="期数（如 12）"
            disabled={phase === 'generating'}
            min={1}
          />
          <button
            className="btn"
            onClick={handleGenerate}
            disabled={phase === 'generating' || !topic.trim()}
          >
            {phase === 'generating' ? '生成中...' : '生成视频'}
          </button>
          <button
            className="btn btn-secondary"
            onClick={handleDemo}
            disabled={phase === 'generating'}
            title="用预设文稿测试视频生成流程（无需 LLM API Key）"
          >
            {customScript ? '示例测试（用自定义文稿）' : '示例测试'}
          </button>
          <button
            className="btn btn-accent"
            onClick={handleSelectTopic}
            disabled={phase === 'generating' || selectingTopic}
            title="让 AI 根据当前热点自动挑选一个热门主题"
          >
            {selectingTopic ? '选题中...' : 'AI 选题'}
          </button>
        </div>

        {selectedTopicInfo && (
          <div className="topic-info">
            <div className="topic-info-row">
              <span className="topic-label">推荐理由：</span>
              <span className="topic-text">{selectedTopicInfo.reason}</span>
            </div>
            <div className="topic-info-row">
              <span className="topic-label">切入角度：</span>
              <span className="topic-text">{selectedTopicInfo.angle}</span>
            </div>
            <button
              className="btn btn-small btn-outline"
              onClick={handleSelectTopic}
              disabled={selectingTopic}
            >
              换一个主题
            </button>
          </div>
        )}

        {/* 自定义文稿输入区 */}
        <div className="cover-upload">
          <div className="cover-upload-label">自定义文稿</div>
          {customScript ? (
            <div className="cover-preview" style={{ alignItems: 'center', gap: 12 }}>
              <span style={{ color: 'var(--text-secondary)', fontSize: 13 }}>
                已拆分为 {customScript.length} 条字幕
              </span>
              <button
                className="btn btn-small btn-danger"
                onClick={clearCustomScript}
                disabled={phase === 'generating'}
              >
                清除重填
              </button>
            </div>
          ) : (
            <div className="script-input-box">
              <textarea
                value={customScriptText}
                onChange={(e) => setCustomScriptText(e.target.value)}
                placeholder="粘贴你的播客文稿/文章内容，点击确定后自动拆分成字幕短句..."
                disabled={phase === 'generating'}
                rows={5}
              />
              <button
                className="btn btn-accent"
                onClick={handleCustomScriptConfirm}
                disabled={phase === 'generating' || !customScriptText.trim()}
                style={{ flexShrink: 0, alignSelf: 'flex-end' }}
              >
                确定拆分
              </button>
            </div>
          )}
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      {/* 自定义文稿拆分后立即显示编辑器（生成前可预览/调整） */}
      {customScript && phase !== 'done' && (
        <div className="result">
          <ScriptEditor
            key="custom-preview"
            script={customScript}
            onRegenerate={(script) => {
              setCustomScript(script);
              handleGenerate();
            }}
            regenerating={regenerating}
          />
        </div>
      )}

      {phase === 'generating' && (
        <div className="status">
          <div className="spinner" />
          <p>正在生成对话文稿、配音和视频，预计需要 1-2 分钟...</p>
        </div>
      )}

      {phase === 'done' && result && (
        <div className="result">
          <ScriptEditor
            key={result.task_id}
            script={result.script}
            onRegenerate={handleRegenerate}
            regenerating={regenerating}
          />
          <PreviewPanel
            taskId={result.task_id}
            coverUrl={result.cover_url}
            videoUrl={result.video_url}
            regenerating={regenerating}
          />
        </div>
      )}

      {phase === 'idle' && (
        <div className="status">
          <p style={{ fontSize: 16 }}>
            输入主题，一键生成两人对话体视频
          </p>
          <p style={{ fontSize: 13, marginTop: 8, color: 'var(--text-muted)' }}>
            LLM 生成文稿 → Edge TTS 男女双声轨 → 模板化封面 → FFmpeg 合成竖屏视频
          </p>
        </div>
      )}
    </div>
  );
}
