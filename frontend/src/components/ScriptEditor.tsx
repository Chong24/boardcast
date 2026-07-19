import { useEffect, useState } from 'react';
import type { DialogueItem } from '../types';

const DRAFT_KEY = 'script_draft';

interface Props {
  script: DialogueItem[];
  onRegenerate: (script: DialogueItem[]) => void;
  regenerating: boolean;
}

export function ScriptEditor({ script, onRegenerate, regenerating }: Props) {
  const [draft, setDraft] = useState<DialogueItem[]>(() => {
    const saved = localStorage.getItem(DRAFT_KEY);
    if (saved) {
      try {
        const data = JSON.parse(saved);
        if (data && Array.isArray(data) && data.length > 0) {
          return data;
        }
      } catch {
        // 解析失败就忽略
      }
    }
    return script.map((item) => ({ ...item }));
  });

  useEffect(() => {
    const saved = localStorage.getItem(DRAFT_KEY);
    if (saved) {
      try {
        const data = JSON.parse(saved);
        if (data && Array.isArray(data) && data.length > 0) {
          return;
        }
      } catch {
        // 解析失败就忽略
      }
    }
    setDraft(script.map((item) => ({ ...item })));
  }, [script]);

  useEffect(() => {
    localStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
  }, [draft]);

  const handleTextChange = (idx: number, text: string) => {
    setDraft((prev) => {
      const next = [...prev];
      next[idx] = { ...next[idx], text };
      return next;
    });
  };

  const handleSpeakerToggle = (idx: number) => {
    setDraft((prev) => {
      const next = [...prev];
      next[idx] = {
        ...next[idx],
        speaker: next[idx].speaker === 'A' ? 'B' : 'A',
      };
      return next;
    });
  };

  const handleDelete = (idx: number) => {
    if (draft.length <= 1) return;
    setDraft((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleInsertAfter = (idx: number, speaker: 'A' | 'B') => {
    setDraft((prev) => {
      const next = [...prev];
      next.splice(idx + 1, 0, { speaker, text: '' });
      return next;
    });
  };

  const handleAddAtEnd = (speaker: 'A' | 'B') => {
    setDraft((prev) => [...prev, { speaker, text: '' }]);
  };

  const handleRegenerate = () => {
    // 检查是否有空行
    const hasEmpty = draft.some((item) => !item.text.trim());
    if (hasEmpty) {
      const ok = window.confirm('文稿中存在空行，空行会以静音占位。确定继续合成吗？');
      if (!ok) return;
    }
    onRegenerate(draft);
  };

  return (
    <div className="panel">
      <div className="panel-header">
        <h2>对话文稿</h2>
        <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
          共 {draft.length} 段 · 点击头像切换性别
        </span>
      </div>
      <div className="panel-body">
        <div className="script-list">
          {draft.map((item, idx) => (
            <div key={idx}>
              <div className="script-item">
                <button
                  className={`speaker-btn ${item.speaker.toLowerCase()}`}
                  onClick={() => handleSpeakerToggle(idx)}
                  title="点击切换说话人"
                >
                  {item.speaker}
                </button>
                <div className="script-content">
                  <textarea
                    value={item.text}
                    onChange={(e) => handleTextChange(idx, e.target.value)}
                    rows={2}
                    placeholder="请输入台词..."
                  />
                  <button
                    className="delete-btn"
                    onClick={() => handleDelete(idx)}
                    title="删除此行"
                  >
                    ×
                  </button>
                </div>
              </div>
              <div className="insert-row">
                <span className="insert-line" />
                <div className="insert-buttons">
                  <button
                    className="insert-btn a"
                    onClick={() => handleInsertAfter(idx, 'A')}
                    title="在此处插入男声"
                  >
                    + 男声
                  </button>
                  <button
                    className="insert-btn b"
                    onClick={() => handleInsertAfter(idx, 'B')}
                    title="在此处插入女声"
                  >
                    + 女声
                  </button>
                </div>
                <span className="insert-line" />
              </div>
            </div>
          ))}
        </div>
        <div className="script-footer">
          <div className="add-row-end">
            <button
              className="add-btn a"
              onClick={() => handleAddAtEnd('A')}
            >
              + 末尾加男声
            </button>
            <button
              className="add-btn b"
              onClick={() => handleAddAtEnd('B')}
            >
              + 末尾加女声
            </button>
          </div>
          <button
            className="btn btn-secondary"
            onClick={handleRegenerate}
            disabled={regenerating}
          >
            {regenerating ? '合成中...' : '重新合成视频'}
          </button>
        </div>
      </div>
    </div>
  );
}
