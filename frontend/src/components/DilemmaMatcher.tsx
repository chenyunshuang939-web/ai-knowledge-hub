import React, { useState } from 'react';
import { requestJson } from '../api';
import type { RecommendResponse, ResourceItem } from '../types';

interface DilemmaMatcherProps {
  currentUserId: number | null;
  onSelectTag: (tagName: string) => void;
  onOpenResource: (item: ResourceItem) => void;
}

export function DilemmaMatcher({
  currentUserId,
  onSelectTag,
  onOpenResource,
}: DilemmaMatcherProps) {
  const [dilemmaQuery, setDilemmaQuery] = useState('');
  const [dilemmaLoading, setDilemmaLoading] = useState(false);
  const [dilemmaError, setDilemmaError] = useState('');
  const [dilemmaResult, setDilemmaResult] = useState<RecommendResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = dilemmaQuery.trim();
    if (!q) {
      setDilemmaResult(null);
      setDilemmaError('');
      return;
    }
    setDilemmaLoading(true);
    setDilemmaError('');
    try {
      const params = new URLSearchParams({ q, limit: '5' });
      if (currentUserId !== null) params.set('user_id', String(currentUserId));
      const data = await requestJson<RecommendResponse>(`/recommend?${params.toString()}`, undefined, '匹配失败');
      setDilemmaResult(data);
    } catch (err: unknown) {
      setDilemmaError(err instanceof Error ? err.message : '匹配失败，请检查后端连接');
    } finally {
      setDilemmaLoading(false);
    }
  };

  return (
    <section style={{ backgroundColor: '#eff6ff', padding: '16px 20px', borderRadius: '12px', border: '1px solid #bfdbfe', marginBottom: '20px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '10px' }}>
        <div>
          <h2 style={{ fontSize: '16px', margin: '0 0 2px 0', color: '#1e3a8a' }}>困境智能匹配（本地离线）</h2>
          <p style={{ fontSize: '12px', margin: 0, color: '#475569' }}>
            输入真实问题或困境，基于站内词典扩展、标签与正文权重、人工评分直接匹配已核验内容。
          </p>
        </div>
      </div>
      <form onSubmit={handleSubmit} style={{ display: 'flex', gap: '10px' }}>
        <input
          type="text"
          value={dilemmaQuery}
          onChange={(e) => setDilemmaQuery(e.target.value)}
          aria-label="输入你的具体困境"
          placeholder="例如：白天老是被会议打断写不了代码、看了很多书却记不住、和伴侣一沟通就吵架..."
          style={{ flex: 1, padding: '10px 14px', borderRadius: '8px', border: '1px solid #93c5fd', fontSize: '14px', backgroundColor: '#fff' }}
        />
        <button
          type="submit"
          disabled={dilemmaLoading}
          style={{ padding: '10px 18px', backgroundColor: '#1d4ed8', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: '500' }}
        >
          {dilemmaLoading ? '匹配中...' : '智能匹配'}
        </button>
        {(dilemmaQuery || dilemmaResult) && (
          <button
            type="button"
            onClick={() => {
              setDilemmaQuery('');
              setDilemmaResult(null);
              setDilemmaError('');
            }}
            style={{ padding: '10px 14px', backgroundColor: '#e2e8f0', color: '#334155', border: 'none', borderRadius: '8px', cursor: 'pointer' }}
          >
            清空
          </button>
        )}
      </form>

      {dilemmaError && (
        <div style={{ marginTop: '10px', fontSize: '13px', color: '#b91c1c' }}>{dilemmaError}</div>
      )}

      {dilemmaResult && (
        <div style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid #bfdbfe' }}>
          {dilemmaResult.recommended_tags.length > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '6px', marginBottom: '12px' }}>
              <span style={{ fontSize: '12px', color: '#1e40af', fontWeight: 600 }}>推荐切入标签：</span>
              {dilemmaResult.recommended_tags.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  onClick={() => onSelectTag(tag)}
                  style={{ fontSize: '12px', padding: '3px 10px', borderRadius: '999px', border: '1px solid #93c5fd', backgroundColor: '#fff', color: '#1d4ed8', cursor: 'pointer' }}
                >
                  #{tag}
                </button>
              ))}
            </div>
          )}

          {dilemmaResult.items.length === 0 ? (
            <div style={{ fontSize: '13px', color: '#64748b', backgroundColor: '#fff', padding: '10px 12px', borderRadius: '8px', border: '1px solid #dbeafe' }}>
              {dilemmaResult.refusal_message ||
                '暂未匹配到高相关已核验内容，建议尝试点击上方分类或补充更具体的关键词。'}
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {dilemmaResult.items.map((entry, idx) => (
                <div
                  key={entry.resource.id}
                  style={{ backgroundColor: '#fff', border: '1px solid #dbeafe', borderRadius: '8px', padding: '10px 12px', display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px' }}
                >
                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '4px' }}>
                      <span style={{ fontSize: '11px', fontWeight: 700, color: '#1d4ed8' }}>#{idx + 1}</span>
                      <button
                        type="button"
                        onClick={() => onOpenResource(entry.resource)}
                        style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontSize: '14px', fontWeight: 600, color: '#111827', textAlign: 'left' }}
                      >
                        {entry.resource.title}
                      </button>
                      <span style={{ fontSize: '11px', padding: '1px 6px', borderRadius: '6px', backgroundColor: '#eff6ff', color: '#1d4ed8' }}>
                        RRF 分 {entry.score}
                      </span>
                      {entry.resource.avg_score !== null && (
                        <span style={{ fontSize: '11px', color: '#b45309' }}>★ {entry.resource.avg_score}</span>
                      )}
                    </div>
                    <div style={{ fontSize: '12px', color: '#475569', marginBottom: '4px' }}>{entry.resource.summary}</div>
                    {entry.matched_chunks.length > 0 && (
                      <div style={{ margin: '6px 0', padding: '6px 10px', backgroundColor: '#f8fafc', borderLeft: '2px solid #60a5fa', borderRadius: '4px', fontSize: '12px', color: '#334155', lineHeight: 1.5 }}>
                        <span style={{ fontWeight: 600, color: '#1e40af' }}>[{entry.matched_chunks[0].heading}] </span>
                        {entry.matched_chunks[0].snippet}
                      </div>
                    )}
                    {entry.match_reasons.length > 0 && (
                      <div style={{ fontSize: '11px', color: '#047857' }}>
                        命中依据：{entry.match_reasons.join(' · ')}
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenResource(entry.resource)}
                    style={{ fontSize: '12px', color: '#2563eb', background: '#eff6ff', border: 'none', borderRadius: '6px', padding: '6px 10px', cursor: 'pointer', whiteSpace: 'nowrap' }}
                  >
                    立即阅读
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
