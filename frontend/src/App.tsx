import { useEffect, useRef, useState } from 'react';
import { ScriptEditor } from './components/ScriptEditor';
import { PreviewPanel } from './components/PreviewPanel';
import {
  fetchTemplates,
  generateVideo,
  generateVideoWithCover,
  generateDemoVideo,
  generateDemoWithCover,
  regenerateVideo,
  changeCover,
  selectTopic,
} from './api/client';
import type {
  DialogueItem,
  GenerateResponse,
  TemplateItem,
} from './types';

type Phase = 'idle' | 'generating' | 'done' | 'error';

export default function App() {
  const [topic, setTopic] = useState('');
  const [templates, setTemplates] = useState<TemplateItem[]>([]);
  const [templateId, setTemplateId] = useState('deep_blue');
  const [phase, setPhase] = useState<Phase>('idle');
  const [error, setError] = useState('');
  const [result, setResult] = useState<GenerateResponse | null>(null);
  const [regenerating, setRegenerating] = useState(false);
  const [coverFile, setCoverFile] = useState<File | null>(null);
  const [coverPreview, setCoverPreview] = useState<string | null>(null);
  const [selectingTopic, setSelectingTopic] = useState(false);
  const [selectedTopicInfo, setSelectedTopicInfo] = useState<{ title: string; reason: string; angle: string } | null>(null);
  const coverInputRef = useRef<HTMLInputElement>(null);

  const handleCoverChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      alert('请选择图片文件');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      alert('图片大小不能超过 10MB');
      return;
    }
    setCoverFile(file);
    const reader = new FileReader();
    reader.onload = (ev) => setCoverPreview(ev.target?.result as string);
    reader.readAsDataURL(file);
  };

  const clearCover = () => {
    setCoverFile(null);
    setCoverPreview(null);
    if (coverInputRef.current) coverInputRef.current.value = '';
  };

  useEffect(() => {
    fetchTemplates()
      .then(setTemplates)
      .catch(() => {
        // 模板加载失败时使用默认值
        setTemplates([
          { id: 'deep_blue', name: '深蓝专业' },
          { id: 'warm_orange', name: '暖橙活力' },
          { id: 'forest_green', name: '森林自然' },
        ]);
      });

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
      const res = coverFile
        ? await generateVideoWithCover(topic.trim(), templateId, coverFile)
        : await generateVideo({ topic: topic.trim(), template_id: templateId });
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
      const res = coverFile
        ? await generateDemoWithCover(coverFile, 'AI 如何改变内容创作')
        : await generateDemoVideo();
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
      const res = await regenerateVideo({ task_id: result.task_id, script, topic });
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

  const handleChangeCover = async (file: File) => {
    if (!result) return;
    setError('');
    try {
      const res = await changeCover(result.task_id, file);
      setResult((prev) =>
        prev
          ? {
              ...prev,
              cover_url: `/api/output/${prev.task_id}/cover_square.png?t=${Date.now()}`,
              video_url: res.video_url,
              segments: res.segments,
            }
          : prev
      );
    } catch (e: any) {
      const msg = e?.response?.data?.detail || e?.message || '更换封面失败';
      setError(typeof msg === 'string' ? msg : JSON.stringify(msg));
      throw e;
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
          <select
            value={templateId}
            onChange={(e) => setTemplateId(e.target.value)}
            disabled={phase === 'generating'}
          >
            {templates.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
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
            {coverFile ? '示例测试（用自定义封面）' : '示例测试'}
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

        {/* 自定义封面上传区 */}
        <div className="cover-upload">
          <div className="cover-upload-label">自定义封面</div>
          {coverPreview ? (
            <div className="cover-preview">
              <img src={coverPreview} alt="封面预览" />
              <button
                className="btn btn-small btn-danger"
                onClick={clearCover}
                disabled={phase === 'generating'}
              >
                更换封面
              </button>
            </div>
          ) : (
            <div className="cover-upload-box">
              <input
                ref={coverInputRef}
                type="file"
                accept="image/*"
                onChange={handleCoverChange}
                disabled={phase === 'generating'}
                id="cover-upload-input"
              />
              <label htmlFor="cover-upload-input" className="cover-upload-btn">
                <span className="plus">+</span>
                <span>上传封面图</span>
              </label>
              <p>支持 JPG/PNG，自动裁剪为正方形（最大 10MB）</p>
            </div>
          )}
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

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
            onChangeCover={handleChangeCover}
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
