import { useRef, useState } from 'react';

interface Props {
  taskId: string;
  coverUrl: string;
  videoUrl: string;
  regenerating: boolean;
  onChangeCover?: (file: File) => Promise<void>;
}

type TabKey = 'video' | 'cover';

export function PreviewPanel({ taskId, coverUrl, videoUrl, regenerating, onChangeCover }: Props) {
  const [tab, setTab] = useState<TabKey>('video');
  const [changingCover, setChangingCover] = useState(false);
  const coverInputRef = useRef<HTMLInputElement>(null);

  // 视频地址加上时间戳避免缓存（重新合成后刷新）
  const freshVideoUrl = `${videoUrl}?t=${Date.now()}`;
  const freshCoverUrl = `${coverUrl}?t=${Date.now()}`;

  const handleCoverUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !onChangeCover) return;
    if (!file.type.startsWith('image/')) {
      alert('请选择图片文件');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      alert('图片大小不能超过 10MB');
      return;
    }
    setChangingCover(true);
    try {
      await onChangeCover(file);
    } catch (err) {
      console.error('更换封面失败', err);
    } finally {
      setChangingCover(false);
      if (coverInputRef.current) coverInputRef.current.value = '';
    }
  };

  return (
    <div className="panel">
      <div className="panel-header">
        <h2>预览</h2>
        <div className="tabs">
          <button
            className={`tab ${tab === 'video' ? 'active' : ''}`}
            onClick={() => setTab('video')}
          >
            视频
          </button>
          <button
            className={`tab ${tab === 'cover' ? 'active' : ''}`}
            onClick={() => setTab('cover')}
          >
            封面
          </button>
        </div>
      </div>
      <div className="preview-content">
        {tab === 'video' ? (
          regenerating || changingCover ? (
            <div style={{ padding: '40px', color: 'var(--text-secondary)' }}>
              <div className="spinner" />
              <p style={{ marginTop: 16 }}>
                {changingCover ? '正在更换封面...' : '正在重新合成视频...'}
              </p>
            </div>
          ) : (
            <video
              key={freshVideoUrl}
              src={freshVideoUrl}
              controls
              autoPlay
              playsInline
              style={{ width: '100%', maxHeight: '600px' }}
            />
          )
        ) : (
          <div className="cover-tab-content">
            <div className="cover-tab-image">
              {changingCover ? (
                <div className="cover-loading">
                  <div className="spinner" />
                  <p>正在处理新封面...</p>
                </div>
              ) : (
                <img src={freshCoverUrl} alt="封面预览" />
              )}
            </div>
            <div className="cover-tab-actions">
              <input
                ref={coverInputRef}
                type="file"
                accept="image/*"
                id="panel-cover-upload"
                onChange={handleCoverUpload}
                disabled={regenerating || changingCover}
                style={{ display: 'none' }}
              />
              <label htmlFor="panel-cover-upload" className="btn btn-secondary">
                更换封面
              </label>
              <p className="hint">上传新图片，自动替换视频中的封面和背景</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
