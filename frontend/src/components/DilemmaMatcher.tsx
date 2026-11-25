import React, { useState } from 'react';
import { requestJson } from '../api';
import type { RagAskResponse, RecommendResponse, ResourceItem } from '../types';

interface DilemmaMatcherProps {
  currentUserId: number | null;
  onSelectTag: (tagName: string) => void;
  onOpenResource: (item: ResourceItem) => void;
  onOpenResourceById: (resourceId: number) => Promise<void>;
}

export function DilemmaMatcher({
  currentUserId,
  onSelectTag,
  onOpenResource,
  onOpenResourceById,
}: DilemmaMatcherProps) {
  const [dilemmaQuery, setDilemmaQuery] = useState('');
  const [dilemmaLoading, setDilemmaLoading] = useState(false);
  const [dilemmaError, setDilemmaError] = useState('');
  const [dilemmaResult, setDilemmaResult] = useState<RecommendResponse | null>(null);

  const [ragLoading, setRagLoading] = useState(false);
  const [ragError, setRagError] = useState('');
  const [ragResult, setRagResult] = useState<RagAskResponse | null>(null);

  const handleRecommend = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = dilemmaQuery.trim();
    if (!q) {
      setDilemmaResult(null);
      setDilemmaError('');
      setRagResult(null);
      setRagError('');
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

  const handleAskRag = async () => {
    const q = dilemmaQuery.trim();
    if (!q) return;
    setRagLoading(true);
    setRagError('');
    try {
      const data = await requestJson<RagAskResponse>(
        '/rag/ask',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: q, user_id: currentUserId, top_k: 5 }),
        },
        'DeepSeek RAG 综合回答失败'
      );
      setRagResult(data);
    } catch (err: unknown) {
      setRagError(err instanceof Error ? err.message : 'DeepSeek 问答失败，请检查 API 配置');
    } finally {
      setRagLoading(false);
    }
  };

  const handleClear = () => {
    setDilemmaQuery('');
    setDilemmaResult(null);
    setDilemmaError('');
    setRagResult(null);
    setRagError('');
  };

  return (
    <section style={{ backgroundColor: '#eff6ff', padding: '16px 20px', borderRadius: '12px', border: '1px solid #bfdbfe', marginBottom: '20px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '10px' }}>
        <div>
          <h2 style={{ fontSize: '16px', margin: '0 0 2px 0', color: '#1e3a8a' }}>
            困境智能匹配 &amp; RAG 行动清单
          </h2>
          <p style={{ fontSize: '12px', margin: 0, color: '#475569' }}>
            支持本地毫秒级混合切片检索，以及基于 DeepSeek（严格绑定站内已核验原文引用与无依据拒答）生成行动建议。
          </p>
        </div>
      </div>

      <form onSubmit={handleRecommend} style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
        <input
          type="text"
          value={dilemmaQuery}
          onChange={(e) => setDilemmaQuery(e.target.value)}
          aria-label="输入你的具体困境"
          placeholder="例如：白天老是被会议打断写不了代码、看了很多书却记不住、和伴侣一沟通就吵架..."
          style={{ flex: 1, minWidth: '240px', padding: '10px 14px', borderRadius: '8px', border: '1px solid #93c5fd', fontSize: '14px', backgroundColor: '#fff' }}
        />
        <button
          type="submit"
          disabled={dilemmaLoading}
          style={{ padding: '10px 16px', backgroundColor: '#1d4ed8', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: 500 }}
        >
          {dilemmaLoading ? '检索中...' : '切片检索'}
        </button>
        <button
          type="button"
          disabled={ragLoading || !dilemmaQuery.trim()}
          onClick={handleAskRag}
          style={{ padding: '10px 16px', backgroundColor: '#059669', color: '#fff', border: 'none', borderRadius: '8px', cursor: ragLoading || !dilemmaQuery.trim() ? 'not-allowed' : 'pointer', fontWeight: 600 }}
        >
          {ragLoading ? 'DeepSeek 综合中...' : '✨ AI 综合解答'}
        </button>
        {(dilemmaQuery || dilemmaResult || ragResult) && (
          <button
            type="button"
            onClick={handleClear}
            style={{ padding: '10px 14px', backgroundColor: '#e2e8f0', color: '#334155', border: 'none', borderRadius: '8px', cursor: 'pointer' }}
          >
            清空
          </button>
        )}
      </form>

      {ragError && (
        <div style={{ marginTop: '10px', fontSize: '13px', color: '#b91c1c', backgroundColor: '#fef2f2', padding: '8px 12px', borderRadius: '8px', border: '1px solid #fecaca' }}>
          {ragError}
        </div>
      )}

      {ragResult && (
        <div style={{ marginTop: '14px', padding: '14px 16px', borderRadius: '10px', backgroundColor: ragResult.refused ? '#fffbeb' : '#ffffff', border: ragResult.refused ? '1px solid #fde68a' : '1px solid #a7f3d0' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '8px' }}>
            <span style={{ fontSize: '13px', fontWeight: 700, color: ragResult.refused ? '#92400e' : '#065f46' }}>
              {ragResult.refused ? '⚠ 已触发站内强引用拒答保护' : '✨ 基于站内已核验资料的行动建议（DeepSeek RAG）'}
            </span>
            <span style={{ fontSize: '11px', color: '#64748b' }}>
              {ragResult.model} · {ragResult.latency_ms} ms
            </span>
          </div>

          {ragResult.refused ? (
            <div style={{ fontSize: '13px', color: '#92400e', lineHeight: 1.6 }}>
              {ragResult.refusal_reason}
            </div>
          ) : (
            <>
              {ragResult.summary && (
                <div style={{ fontSize: '14px', color: '#0f172a', fontWeight: 500, lineHeight: 1.6, marginBottom: '12px', padding: '8px 12px', backgroundColor: '#f0fdf4', borderRadius: '8px' }}>
                  {ragResult.summary}
                </div>
              )}

              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '12px' }}>
                {ragResult.action_items.map((act, idx) => (
                  <div key={idx} style={{ padding: '10px 12px', backgroundColor: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '4px' }}>
                      <span style={{ fontSize: '13px', fontWeight: 600, color: '#1e293b' }}>
                        {idx + 1}. {act.title}
                      </span>
                      {act.citation_indices.map((cIdx) => (
                        <span
                          key={cIdx}
                          style={{ fontSize: '11px', padding: '1px 6px', borderRadius: '999px', backgroundColor: '#dbeafe', color: '#1d4ed8', fontWeight: 600 }}
                        >
                          [{cIdx}]
                        </span>
                      ))}
                    </div>
                    <div style={{ fontSize: '13px', color: '#475569', lineHeight: 1.6 }}>{act.detail}</div>
                  </div>
                ))}
              </div>

              {ragResult.citations.length > 0 && (
                <div style={{ borderTop: '1px solid #e2e8f0', paddingTop: '10px' }}>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: '#334155', marginBottom: '6px' }}>
                    参考依据（点击直达站内全文 / 片段来源）：
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                    {ragResult.citations.map((cite) => (
                      <div
                        key={cite.citation_index}
                        style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '10px', padding: '8px 10px', backgroundColor: '#f8fafc', borderRadius: '6px', borderLeft: '3px solid #2563eb' }}
                      >
                        <div style={{ flex: 1 }}>
                          <div style={{ fontSize: '12px', fontWeight: 600, color: '#1e3a8a', marginBottom: '2px' }}>
                            [{cite.citation_index}] {cite.title}
                            {cite.heading && <span style={{ fontWeight: 400, color: '#475569' }}> · {cite.heading}</span>}
                          </div>
                          {cite.quote && (
                            <div style={{ fontSize: '12px', color: '#475569', lineHeight: 1.5 }}>{cite.quote}</div>
                          )}
                        </div>
                        <button
                          type="button"
                          onClick={() => onOpenResourceById(cite.resource_id)}
                          style={{ fontSize: '12px', color: '#2563eb', background: '#eff6ff', border: 'none', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer', whiteSpace: 'nowrap' }}
                        >
                          阅读原文
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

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
                '暂未匹配到相关已核验内容，建议尝试点击上方分类或补充更具体的关键词。'}
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {dilemmaResult.low_confidence && dilemmaResult.notice && (
                <div style={{ fontSize: '12px', color: '#92400e', backgroundColor: '#fffbeb', padding: '7px 10px', borderRadius: '6px', border: '1px solid #fde68a' }}>
                  {dilemmaResult.notice}
                </div>
              )}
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
