import { useState } from 'react';

interface Props {
  taskId: string;
  coverUrl: string;
  videoUrl: string;
  regenerating: boolean;
}

type TabKey = 'video' | 'cover';

// 支持的封面比例
const COVER_RATIOS = [
  { key: '16:9', label: '16:9 横屏', filename: 'cover.png', desc: '抖音/B站横版' },
  { key: '4:3',  label: '4:3 横屏',  filename: 'cover_4x3.png', desc: '公众号/视频号' },
  { key: '3:4',  label: '3:4 竖屏',  filename: 'cover_3x4.png', desc: '小红书/朋友圈' },
] as const;

type RatioKey = typeof COVER_RATIOS[number]['key'];

export function PreviewPanel({ taskId, coverUrl, videoUrl, regenerating }: Props) {
  const [tab, setTab] = useState<TabKey>('video');
  const [downloading, setDownloading] = useState<string | null>(null); // 当前正在下载的比例，null=无
  const [selectedRatio, setSelectedRatio] = useState<RatioKey>('16:9');

  // 后端返回的 URL 已经包含时间戳，直接使用即可
  const freshVideoUrl = videoUrl;
  const freshCoverUrl = coverUrl;

  // 根据选择的比例构建下载 URL
  const getCoverDownloadUrl = (ratio: RatioKey): string => {
    const base = freshCoverUrl.split('?')[0]; // 去掉时间戳
    // base 格式: /api/output/{task_id}/cover.png
    const ratioInfo = COVER_RATIOS.find(r => r.key === ratio);
    if (!ratioInfo) return freshCoverUrl;
    // 替换文件名部分
    return base.replace(/cover(_\dx\d)?\.png$/, ratioInfo.filename);
  };

  const handleDownloadCover = async (ratio: RatioKey = selectedRatio) => {
    if (!taskId || downloading) return;
    setDownloading(ratio);
    try {
      const downloadUrl = `/api/download-cover/${taskId}?ratio=${encodeURIComponent(ratio)}`;
      const response = await fetch(downloadUrl);
      if (!response.ok) throw new Error('下载失败');
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const ratioInfo = COVER_RATIOS.find(r => r.key === ratio);
      a.download = `podcast-cover-${taskId}-${ratioInfo?.label.replace(/\s+/g, '-') || 'cover'}.png`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      console.error('下载封面失败', err);
      alert('下载失败，请重试');
    } finally {
      setDownloading(null);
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

            {/* 比例选择 + 下载按钮 */}
            <div className="cover-tab-actions">
              <div className="cover-ratio-selector">
                <span className="ratio-label">选择比例：</span>
                {COVER_RATIOS.map(ratio => (
                  <button
                    key={ratio.key}
                    className={`btn btn-ratio ${selectedRatio === ratio.key ? 'active' : ''}`}
                    onClick={() => setSelectedRatio(ratio.key)}
                    title={ratio.desc}
                  >
                    {ratio.label}
                  </button>
                ))}
              </div>
              <div className="cover-download-row">
                <button
                  className="btn btn-secondary"
                  onClick={() => handleDownloadCover(selectedRatio)}
                  disabled={regenerating || !!downloading || !taskId}
                >
                  {downloading === selectedRatio ? '下载中...' : `下载 ${selectedRatio} 封面`}
                </button>
              </div>
              {/* 一键下载全部 */}
              <button
                className="btn btn-outline"
                onClick={() => COVER_RATIOS.forEach(r => handleDownloadCover(r.key))}
                disabled={regenerating || !!downloading || !taskId}
                style={{ marginTop: 8, width: '100%' }}
              >
                {downloading ? '下载中...' : '一键下载全部比例（3张）'}
              </button>
              <p className="hint">
                {(() => {
                  const info = COVER_RATIOS.find(r => r.key === selectedRatio);
                  return info ? `${info.label}（${info.desc}）` : '';
                })()}
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
