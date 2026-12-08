import React, { useState } from 'react';
import { requestJson } from '../api';
import type { CategoryItem, FeedSyncResponse, RssSourceItem } from '../types';

interface FeedCurationPanelProps {
  categories: CategoryItem[];
  onSynced: () => Promise<void>;
  onOpenPendingQueue: () => void;
}

export function FeedCurationPanel({
  categories,
  onSynced,
  onOpenPendingQueue,
}: FeedCurationPanelProps) {
  const [open, setOpen] = useState(false);
  const [feeds, setFeeds] = useState<RssSourceItem[]>([]);
  const [loadingFeeds, setLoadingFeeds] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [syncingFeedId, setSyncingFeedId] = useState<number | 'all' | null>(null);
  const [aiEnrich, setAiEnrich] = useState(true);
  const [syncLimit, setSyncLimit] = useState(3);
  const [syncReports, setSyncReports] = useState<FeedSyncResponse[]>([]);
  const [errorMsg, setErrorMsg] = useState('');

  const [showAddForm, setShowAddForm] = useState(false);
  const [newName, setNewName] = useState('');
  const [newUrl, setNewUrl] = useState('');
  const [newCatId, setNewCatId] = useState<number | ''>('');
  const [newTags, setNewTags] = useState('');
  const [adding, setAdding] = useState(false);

  const loadFeeds = async () => {
    setLoadingFeeds(true);
    setErrorMsg('');
    try {
      const data = await requestJson<RssSourceItem[]>('/feeds', undefined, '加载订阅源失败');
      setFeeds(data);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : '加载订阅源失败');
    } finally {
      setLoadingFeeds(false);
    }
  };

  const handleToggleOpen = () => {
    const next = !open;
    setOpen(next);
    if (next) {
      void loadFeeds();
    }
  };

  const handleSeedDefaults = async () => {
    setSeeding(true);
    setErrorMsg('');
    try {
      const data = await requestJson<RssSourceItem[]>(
        '/feeds/seed-defaults',
        { method: 'POST' },
        '导入推荐源失败'
      );
      setFeeds(data);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : '导入推荐源失败');
    } finally {
      setSeeding(false);
    }
  };

  const handleAddFeed = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim() || !newUrl.trim()) return;
    setAdding(true);
    setErrorMsg('');
    try {
      const tagsArray = newTags
        .split(/[,，]/)
        .map((t) => t.trim())
        .filter((t) => t.length > 0);
      await requestJson<RssSourceItem>(
        '/feeds',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            name: newName.trim(),
            feed_url: newUrl.trim(),
            default_primary_category_id: newCatId === '' ? null : newCatId,
            default_tags: tagsArray,
          }),
        },
        '添加订阅源失败'
      );
      setNewName('');
      setNewUrl('');
      setNewCatId('');
      setNewTags('');
      setShowAddForm(false);
      await loadFeeds();
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : '添加订阅源失败');
    } finally {
      setAdding(false);
    }
  };

  const handleDeleteFeed = async (feedId: number) => {
    if (!window.confirm('确认移除该订阅源？（已采集的内容不受影响）')) return;
    setErrorMsg('');
    try {
      await requestJson<{ message: string; id: number }>(
        `/feeds/${feedId}`,
        { method: 'DELETE' },
        '删除订阅源失败'
      );
      setFeeds((prev) => prev.filter((f) => f.id !== feedId));
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : '删除订阅源失败');
    }
  };

  const handleSyncSingle = async (feedId: number) => {
    setSyncingFeedId(feedId);
    setErrorMsg('');
    setSyncReports([]);
    try {
      const report = await requestJson<FeedSyncResponse>(
        `/feeds/${feedId}/sync`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ limit: syncLimit, ai_enrich: aiEnrich }),
        },
        '拉取订阅源失败'
      );
      setSyncReports([report]);
      await loadFeeds();
      await onSynced();
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : '拉取订阅源失败');
    } finally {
      setSyncingFeedId(null);
    }
  };

  const handleSyncAll = async () => {
    setSyncingFeedId('all');
    setErrorMsg('');
    setSyncReports([]);
    try {
      const reports = await requestJson<FeedSyncResponse[]>(
        '/feeds/sync-all',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ limit: syncLimit, ai_enrich: aiEnrich }),
        },
        '批量拉取失败'
      );
      setSyncReports(reports);
      await loadFeeds();
      await onSynced();
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : '批量拉取失败');
    } finally {
      setSyncingFeedId(null);
    }
  };

  const totalInserted = syncReports.reduce((acc, r) => acc + r.inserted_pending, 0);

  return (
    <section className="jade-panel" style={{ marginBottom: '28px', padding: '18px 20px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
        <button
          type="button"
          aria-expanded={open}
          onClick={handleToggleOpen}
          style={{ fontSize: '15px', fontWeight: 600, cursor: 'pointer', background: 'none', border: 'none', padding: 0, color: '#0f172a', textAlign: 'left' }}
        >
          {open ? '▾ ' : '▸ '}
          全网优质源汇聚（RSS / Atom 自动抽取全文 → 待核验队列）
        </button>
        <span style={{ fontSize: '12px', color: '#64748b' }}>
          支持 trafilatura + Jina Reader 深度正文抽取，自动去重且全部先入待核验队列
        </span>
      </div>

      {open && (
        <div style={{ marginTop: '14px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap', fontSize: '12px', color: '#334155' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '5px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={aiEnrich}
                  onChange={(e) => setAiEnrich(e.target.checked)}
                />
                <span>启用 DeepSeek 自动中文导读与 6×28 预归类</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span>单源拉取篇数：</span>
                <select
                  className="jade-input"
                  value={syncLimit}
                  onChange={(e) => setSyncLimit(Number(e.target.value))}
                  style={{ padding: '4px 8px', fontSize: '12px' }}
                >
                  <option value={1}>1 篇</option>
                  <option value={2}>2 篇</option>
                  <option value={3}>3 篇</option>
                  <option value={5}>5 篇</option>
                </select>
              </label>
            </div>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <button
                type="button"
                className="jade-btn"
                onClick={() => setShowAddForm((prev) => !prev)}
                style={{ padding: '6px 12px', fontSize: '12px', color: '#1d4ed8' }}
              >
                {showAddForm ? '取消添加' : '+ 添加订阅源'}
              </button>
              <button
                type="button"
                className="jade-btn"
                disabled={seeding}
                onClick={handleSeedDefaults}
                style={{ padding: '6px 12px', fontSize: '12px', color: '#0f766e' }}
              >
                {seeding ? '导入中...' : '导入 5 个经典思想源'}
              </button>
              {feeds.length > 0 && (
                <button
                  type="button"
                  className="jade-btn-primary"
                  disabled={syncingFeedId !== null}
                  onClick={handleSyncAll}
                  style={{ padding: '6px 14px', fontSize: '12px' }}
                >
                  {syncingFeedId === 'all' ? '批量抓取中...' : '全部源拉取最新全文'}
                </button>
              )}
            </div>
          </div>

          {showAddForm && (
            <form onSubmit={handleAddFeed} className="jade-subcard" style={{ padding: '12px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                <input
                  type="text"
                  className="jade-input"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="订阅源名称（如：Farnam Street）"
                  required
                  style={{ flex: 1, minWidth: '170px', padding: '8px 10px', fontSize: '13px' }}
                />
                <input
                  type="url"
                  className="jade-input"
                  value={newUrl}
                  onChange={(e) => setNewUrl(e.target.value)}
                  placeholder="RSS / Atom 链接（如：https://fs.blog/feed/）"
                  required
                  style={{ flex: 2, minWidth: '240px', padding: '8px 10px', fontSize: '13px' }}
                />
              </div>
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
                <select
                  className="jade-input"
                  value={newCatId}
                  onChange={(e) => setNewCatId(e.target.value ? Number(e.target.value) : '')}
                  style={{ flex: 1, minWidth: '180px', padding: '8px 10px', fontSize: '13px' }}
                >
                  <option value="">默认主域（选填，AI 优先判定）</option>
                  {categories.map((cat, idx) => (
                    <option key={cat.id} value={cat.id}>
                      0{idx + 1} · {cat.name}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  className="jade-input"
                  value={newTags}
                  onChange={(e) => setNewTags(e.target.value)}
                  placeholder="默认补充标签（选填，逗号分隔）"
                  style={{ flex: 2, minWidth: '200px', padding: '8px 10px', fontSize: '13px' }}
                />
                <button
                  type="submit"
                  className="jade-btn-emerald"
                  disabled={adding}
                  style={{ padding: '8px 14px', fontSize: '12px' }}
                >
                  {adding ? '保存中...' : '保存订阅源'}
                </button>
              </div>
            </form>
          )}

          {errorMsg && (
            <div style={{ padding: '10px 12px', borderRadius: '8px', backgroundColor: '#fff1f2', color: '#be123c', fontSize: '12px' }}>
              {errorMsg}
            </div>
          )}

          {loadingFeeds ? (
            <div style={{ fontSize: '13px', color: '#64748b' }}>加载订阅源列表...</div>
          ) : feeds.length === 0 ? (
            <div className="jade-subcard" style={{ padding: '14px', fontSize: '13px', color: '#475569' }}>
              还没有配置 RSS 订阅源。可点击右上角「导入 5 个经典思想源」（Farnam Street、Paul Graham、Collaborative Fund、Our World in Data、Aeon）或添加你常读的博客 RSS。
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {feeds.map((feed) => (
                <div
                  key={feed.id}
                  className="jade-subcard"
                  style={{ padding: '10px 14px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}
                >
                  <div style={{ minWidth: '220px', flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                      <strong style={{ fontSize: '13px', color: '#0f172a' }}>{feed.name}</strong>
                      {feed.default_primary_category_name && (
                        <span style={{ fontSize: '11px', padding: '1px 7px', borderRadius: '6px', backgroundColor: 'rgba(219,234,254,0.72)', color: '#1e40af' }}>
                          {feed.default_primary_category_name}
                        </span>
                      )}
                    </div>
                    <div style={{ fontSize: '12px', color: '#64748b', marginTop: '2px', wordBreak: 'break-all' }}>
                      {feed.feed_url}
                    </div>
                    {feed.last_status && (
                      <div style={{ fontSize: '11px', color: '#047857', marginTop: '3px' }}>
                        最近同步（{feed.last_fetched_at ?? '-'}）：{feed.last_status}
                      </div>
                    )}
                  </div>
                  <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                    <button
                      type="button"
                      className="jade-btn"
                      disabled={syncingFeedId !== null}
                      onClick={() => handleSyncSingle(feed.id)}
                      style={{ padding: '5px 11px', fontSize: '12px', color: '#1d4ed8' }}
                    >
                      {syncingFeedId === feed.id ? '抓取中...' : `拉取最新 ${syncLimit} 篇`}
                    </button>
                    <button
                      type="button"
                      className="jade-btn"
                      disabled={syncingFeedId !== null}
                      onClick={() => handleDeleteFeed(feed.id)}
                      style={{ padding: '5px 9px', fontSize: '12px', color: '#dc2626' }}
                    >
                      移除
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {syncReports.length > 0 && (
            <div className="jade-subcard" style={{ padding: '12px 14px', borderColor: '#a7f3d0', backgroundColor: 'rgba(236, 253, 245, 0.72)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '8px' }}>
                <strong style={{ fontSize: '13px', color: '#065f46' }}>
                  本次拉取完成：共新增 {totalInserted} 篇进入待核验队列
                </strong>
                {totalInserted > 0 && (
                  <button
                    type="button"
                    className="jade-btn-emerald"
                    onClick={onOpenPendingQueue}
                    style={{ padding: '5px 12px', fontSize: '12px' }}
                  >
                    前往待核验队列审阅发布 →
                  </button>
                )}
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '12px', color: '#334155' }}>
                {syncReports.flatMap((rep) =>
                  rep.entries.map((entry, idx) => (
                    <div key={`${rep.feed_id}-${idx}`}>
                      <span
                        style={{
                          fontWeight: 600,
                          color:
                            entry.status === 'inserted_pending'
                              ? '#047857'
                              : entry.status === 'skipped_duplicate'
                                ? '#64748b'
                                : '#dc2626',
                        }}
                      >
                        [{entry.status === 'inserted_pending' ? '新入待核验' : entry.status === 'skipped_duplicate' ? '已去重' : '失败'}]
                      </span>{' '}
                      <span>{entry.title}</span>
                      {entry.detail && <span style={{ color: '#64748b' }}> — {entry.detail}</span>}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
