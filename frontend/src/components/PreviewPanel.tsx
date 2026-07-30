import { useState } from 'react';

interface Props {
  taskId: string;
  coverUrl: string;
  videoUrl: string;
  regenerating: boolean;
}

type TabKey = 'video' | 'cover';

export function PreviewPanel({ taskId: _taskId, coverUrl, videoUrl, regenerating }: Props) {
  const [tab, setTab] = useState<TabKey>('video');
  const [downloading, setDownloading] = useState(false);

  // 后端返回的 URL 已经包含时间戳，直接使用即可
  const freshVideoUrl = videoUrl;
  const freshCoverUrl = coverUrl;

  const handleDownloadCover = async () => {
    if (!freshCoverUrl || downloading) return;
    setDownloading(true);
    try {
      // 从 URL 获取文件名（默认 cover.png）
      const urlParts = freshCoverUrl.split('?')[0].split('/');
      const filename = urlParts[urlParts.length - 1] || 'cover.png';
      const response = await fetch(freshCoverUrl);
      if (!response.ok) throw new Error('下载失败');
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      console.error('下载封面失败', err);
      alert('下载失败，请重试');
    } finally {
      setDownloading(false);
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
          regenerating ? (
            <div style={{ padding: '40px', color: 'var(--text-secondary)' }}>
              <div className="spinner" />
              <p style={{ marginTop: 16 }}>正在重新合成视频...</p>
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
              {downloading ? (
                <div className="cover-loading">
                  <div className="spinner" />
                  <p>正在准备下载...</p>
                </div>
              ) : (
                <img src={freshCoverUrl} alt="封面预览" />
              )}
            </div>
            <div className="cover-tab-actions">
              <button
                className="btn btn-secondary"
                onClick={handleDownloadCover}
                disabled={regenerating || downloading || !freshCoverUrl}
              >
                {downloading ? '下载中...' : '下载封面'}
              </button>
              <p className="hint">下载高清封面图片至本地，可用于各平台发布</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
