import React, { useState, useEffect } from 'react';
import type { ResourceItem } from './types';

const API_BASE = 'http://localhost:8000/api';

export default function App() {
  const [resources, setResources] = useState<ResourceItem[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(false);

  const [title, setTitle] = useState('');
  const [summary, setSummary] = useState('');
  const [tagsInput, setTagsInput] = useState('');
  const [content, setContent] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const [selectedItem, setSelectedItem] = useState<ResourceItem | null>(null);

  const fetchResources = async (keyword: string = '') => {
    setLoading(true);
    try {
      const url = keyword.trim()
        ? `${API_BASE}/resources?q=${encodeURIComponent(keyword.trim())}`
        : `${API_BASE}/resources`;
      const res = await fetch(url);
      if (res.ok) {
        const data: ResourceItem[] = await res.json();
        setResources(data);
      }
    } catch (err) {
      console.error('获取列表失败:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchResources();
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    fetchResources(searchQuery);
  };

  const handleAddResource = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim()) return;
    setSubmitting(true);

    const tagsArray = tagsInput
      .split(/[,，]/)
      .map((t) => t.trim())
      .filter((t) => t.length > 0);

    try {
      const res = await fetch(`${API_BASE}/resources`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title,
          summary,
          tags: tagsArray,
          content,
        }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '保存失败');
      }
      setTitle('');
      setSummary('');
      setTagsInput('');
      setContent('');
      setSearchQuery('');
      await fetchResources();
    } catch (err: any) {
      alert(`添加失败: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('确定要删除这篇文章吗？')) return;
    try {
      const res = await fetch(`${API_BASE}/resources/${id}`, {
        method: 'DELETE',
      });
      if (res.ok) {
        setResources((prev) => prev.filter((item) => item.id !== id));
        if (selectedItem?.id === id) setSelectedItem(null);
      }
    } catch (err) {
      alert('删除失败，请检查后端连接');
    }
  };

  return (
    <div style={{ maxWidth: '960px', margin: '0 auto', padding: '24px', fontFamily: 'system-ui, sans-serif', color: '#1f2937' }}>
      <h1 style={{ fontSize: '24px', fontWeight: 'bold', marginBottom: '24px', borderBottom: '1px solid #e5e7eb', paddingBottom: '12px' }}>
        个人知识与文章收藏夹
      </h1>

      <section style={{ backgroundColor: '#f8fafc', padding: '16px 20px', borderRadius: '12px', border: '1px solid #e2e8f0', marginBottom: '28px' }}>
        <form onSubmit={handleSearch} style={{ display: 'flex', gap: '10px' }}>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="输入关键词搜索标题、摘要或正文..."
            style={{ flex: 1, padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
          />
          <button
            type="submit"
            style={{ padding: '10px 20px', backgroundColor: '#2563eb', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: '500' }}
          >
            搜索
          </button>
          {searchQuery && (
            <button
              type="button"
              onClick={() => {
                setSearchQuery('');
                fetchResources('');
              }}
              style={{ padding: '10px 16px', backgroundColor: '#e2e8f0', color: '#334155', border: 'none', borderRadius: '8px', cursor: 'pointer' }}
            >
              重置
            </button>
          )}
        </form>
      </section>

      <section style={{ marginBottom: '32px', backgroundColor: '#fff', padding: '20px', borderRadius: '12px', border: '1px solid #e5e7eb' }}>
        <h2 style={{ fontSize: '16px', fontWeight: '600', marginBottom: '14px' }}>新增文章收藏</h2>
        <form onSubmit={handleAddResource} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="文章标题（必填）"
            required
            style={{ padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
          />
          <div style={{ display: 'flex', gap: '10px' }}>
            <input
              type="text"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              placeholder="标签（多个标签用逗号分隔，如：金融, Python, 笔记）"
              style={{ flex: 1, padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
            />
            <input
              type="text"
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="一句话摘要（选填，留空则自动截取正文前100字）"
              style={{ flex: 1, padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
            />
          </div>
          <textarea
            rows={4}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="粘贴或输入文章正文内容（必填）..."
            required
            style={{ padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px', resize: 'vertical' }}
          />
          <button
            type="submit"
            disabled={submitting}
            style={{ alignSelf: 'flex-start', padding: '10px 22px', backgroundColor: '#059669', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: '500' }}
          >
            {submitting ? '保存中...' : '保存到数据库'}
          </button>
        </form>
      </section>

      <section>
        <h2 style={{ fontSize: '16px', fontWeight: '600', marginBottom: '14px' }}>
          已收藏内容（{loading ? '加载中...' : resources.length}）
        </h2>
        {resources.length === 0 && !loading ? (
          <div style={{ textAlign: 'center', padding: '40px', color: '#9ca3af', border: '1px dashed #d1d5db', borderRadius: '10px' }}>
            暂无匹配的文章记录，请在上方添加第一篇内容。
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '16px' }}>
            {resources.map((item) => (
              <div
                key={item.id}
                style={{ border: '1px solid #e5e7eb', borderRadius: '10px', padding: '16px', backgroundColor: '#fff', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}
              >
                <div>
                  <h3 style={{ fontSize: '16px', fontWeight: '600', margin: '0 0 8px 0', color: '#111827' }}>{item.title}</h3>
                  <p style={{ fontSize: '13px', color: '#4b5563', lineHeight: '1.5', margin: '0 0 12px 0' }}>{item.summary}</p>
                </div>

                <div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginBottom: '12px' }}>
                    {item.tags.map((tag, idx) => (
                      <span key={idx} style={{ fontSize: '12px', backgroundColor: '#eff6ff', color: '#1d4ed8', padding: '2px 8px', borderRadius: '999px' }}>
                        #{tag}
                      </span>
                    ))}
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: '1px solid #f3f4f6', paddingTop: '10px' }}>
                    <span style={{ fontSize: '11px', color: '#9ca3af' }}>{item.created_at}</span>
                    <div style={{ display: 'flex', gap: '8px' }}>
                      <button
                        onClick={() => setSelectedItem(item)}
                        style={{ fontSize: '12px', color: '#2563eb', background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                      >
                        阅读全文
                      </button>
                      <button
                        onClick={() => handleDelete(item.id)}
                        style={{ fontSize: '12px', color: '#dc2626', background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                      >
                        删除
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {selectedItem && (
        <div
          onClick={() => setSelectedItem(null)}
          style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.45)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '20px', zIndex: 50 }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{ backgroundColor: '#fff', borderRadius: '12px', maxWidth: '680px', width: '100%', maxHeight: '80vh', overflowY: 'auto', padding: '24px' }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}>
              <h2 style={{ fontSize: '20px', fontWeight: 'bold', margin: 0 }}>{selectedItem.title}</h2>
              <button
                onClick={() => setSelectedItem(null)}
                style={{ fontSize: '18px', background: 'none', border: 'none', cursor: 'pointer', color: '#6b7280' }}
              >
                ✕
              </button>
            </div>
            <div style={{ fontSize: '12px', color: '#6b7280', marginBottom: '16px' }}>收录时间：{selectedItem.created_at}</div>
            <div style={{ whiteSpace: 'pre-wrap', lineHeight: '1.7', fontSize: '14px', color: '#374151' }}>{selectedItem.content}</div>
          </div>
        </div>
      )}
    </div>
  );
}
