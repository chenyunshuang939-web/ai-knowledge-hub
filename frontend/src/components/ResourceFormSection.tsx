import React, { useState } from 'react';
import { requestJson } from '../api';
import type { CategoryItem, ContentType, DisplayMode, ResourceItem, UrlMetadataResponse } from '../types';

interface ResourceFormSectionProps {
  formOpen: boolean;
  editingResource: ResourceItem | null;
  categories: CategoryItem[];
  selectedCategory: CategoryItem | null;
  selectedCategoryId: number | null;
  currentUserId: number | null;
  onToggleOpen: () => void;
  onCancelEdit: () => void;
  onSaved: (isEditing: boolean) => Promise<void>;
}

export function ResourceFormSection({
  formOpen,
  editingResource,
  categories,
  selectedCategory,
  selectedCategoryId,
  currentUserId,
  onToggleOpen,
  onCancelEdit,
  onSaved,
}: ResourceFormSectionProps) {
  const [title, setTitle] = useState(() => editingResource?.title ?? '');
  const [summary, setSummary] = useState(() => editingResource?.summary ?? '');
  const [author, setAuthor] = useState(() => editingResource?.author ?? '');
  const [sourceUrl, setSourceUrl] = useState(() => editingResource?.source_url ?? '');
  const [contentType, setContentType] = useState<ContentType>(() => editingResource?.content_type ?? 'article');
  const [displayMode, setDisplayMode] = useState<DisplayMode>(() => editingResource?.display_mode ?? 'full_text');
  const [primaryCategoryId, setPrimaryCategoryId] = useState<number | ''>(
    () => editingResource?.primary_category_id ?? selectedCategoryId ?? ''
  );
  const [tagsInput, setTagsInput] = useState(() => (editingResource ? editingResource.tags.join(', ') : ''));
  const [content, setContent] = useState(() => editingResource?.content ?? '');
  const [verifyUrlOnSave, setVerifyUrlOnSave] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [fetchingMetaMode, setFetchingMetaMode] = useState<'none' | 'plain' | 'ai'>('none');
  const [metaNotice, setMetaNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const fetchingMeta = fetchingMetaMode !== 'none';

  const resetFields = () => {
    setTitle('');
    setSummary('');
    setAuthor('');
    setSourceUrl('');
    setContentType('article');
    setDisplayMode('full_text');
    setPrimaryCategoryId(selectedCategoryId ?? '');
    setTagsInput('');
    setContent('');
    setVerifyUrlOnSave(true);
    setMetaNotice(null);
  };

  const handleFetchUrlMetadata = async (aiEnrich: boolean) => {
    const targetUrl = sourceUrl.trim();
    if (!targetUrl) {
      setMetaNotice({ type: 'err', text: '请先输入或粘贴原文链接' });
      return;
    }
    setFetchingMetaMode(aiEnrich ? 'ai' : 'plain');
    setMetaNotice(null);
    try {
      const data = await requestJson<UrlMetadataResponse>(
        '/metadata/fetch',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            url: targetUrl,
            use_jina_fallback: true,
            ai_enrich: aiEnrich,
          }),
        },
        '读取网页信息失败'
      );
      setSourceUrl(data.url || targetUrl);
      if (data.title) setTitle(data.title);
      if (data.author) setAuthor(data.author);
      if (data.summary) setSummary(data.summary);
      if (data.suggested_content_type) setContentType(data.suggested_content_type);
      if (data.suggested_primary_category_id !== null) {
        setPrimaryCategoryId(data.suggested_primary_category_id);
      }
      if (data.suggested_tags && data.suggested_tags.length > 0) {
        setTagsInput(data.suggested_tags.join(', '));
      }
      if (data.content_valid && data.content) {
        setContent(data.content);
        if (editingResource === null) {
          setDisplayMode('full_text');
        }
      }
      setMetaNotice({
        type: data.content_valid ? 'ok' : 'err',
        text:
          data.content_warning ||
          (data.title || data.summary
            ? '已读取网页标题与简介，你可以继续修改或补充标签'
            : '已连接网页但未提取到标题/简介，请手动补充'),
      });
    } catch (err: unknown) {
      setMetaNotice({
        type: 'err',
        text: err instanceof Error ? err.message : '读取网页信息失败，请手动填写',
      });
    } finally {
      setFetchingMetaMode('none');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    if (displayMode === 'full_text' && !content.trim()) return;
    if (displayMode === 'link_only' && !sourceUrl.trim()) return;

    setSubmitting(true);
    try {
      const tagsArray = tagsInput
        .split(/[,，]/)
        .map((t) => t.trim())
        .filter((t) => t.length > 0);
      const isEditing = editingResource !== null;
      const path = isEditing
        ? `/resources/${editingResource.id}${currentUserId !== null ? `?user_id=${currentUserId}` : ''}`
        : '/resources';
      await requestJson<ResourceItem>(
        path,
        {
          method: isEditing ? 'PUT' : 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title,
            summary,
            author,
            source_url: sourceUrl,
            content_type: contentType,
            display_mode: displayMode,
            tags: tagsArray,
            content,
            primary_category_id: primaryCategoryId === '' ? null : primaryCategoryId,
            category_id: primaryCategoryId === '' ? selectedCategoryId : primaryCategoryId,
            verify_url: Boolean(sourceUrl.trim()) && verifyUrlOnSave,
            review_status: editingResource ? editingResource.review_status : 'published',
            curation_source: editingResource ? editingResource.curation_source : 'manual',
          }),
        },
        '保存失败'
      );
      resetFields();
      await onSaved(isEditing);
    } catch (err: unknown) {
      alert(`保存失败: ${err instanceof Error ? err.message : '请检查后端连接'}`);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="jade-panel" style={{ marginBottom: '32px', padding: '20px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px' }}>
        <button
          type="button"
          aria-expanded={formOpen}
          onClick={() => {
            if (formOpen && editingResource !== null) {
              onCancelEdit();
            } else {
              onToggleOpen();
            }
          }}
          style={{ fontSize: '16px', fontWeight: '600', cursor: 'pointer', background: 'none', border: 'none', padding: 0, color: '#111827', textAlign: 'left' }}
        >
          {formOpen ? '▾ ' : '▸ '}
          {editingResource !== null ? `正在编辑：${title || '未命名内容'}` : '收录一篇值得阅读的内容'}
        </button>
        {editingResource !== null && (
          <button
            type="button"
            className="jade-btn"
            onClick={onCancelEdit}
            style={{ fontSize: '12px', color: '#64748b', padding: '4px 10px' }}
          >
            取消编辑
          </button>
        )}
      </div>

      {formOpen && (
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginTop: '14px' }}>
          <div className="jade-subcard" style={{ fontSize: '12px', color: '#475569', padding: '8px 12px' }}>
            录入准则：主领域单选（第一属性互斥）· 小类标签多选（1~3 个跨界关联标签）
          </div>
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' }}>
            <input
              type="url"
              className="jade-input"
              value={sourceUrl}
              onChange={(e) => setSourceUrl(e.target.value)}
              placeholder={displayMode === 'link_only' ? '原文链接（必填，粘贴后可点击右侧自动读取信息）' : '原文链接（选填，粘贴后可点击右侧自动读取信息）'}
              required={displayMode === 'link_only'}
              style={{ flex: 1, minWidth: '240px', padding: '10px 14px', fontSize: '14px' }}
            />
            <button
              type="button"
              className="jade-btn"
              disabled={fetchingMeta}
              onClick={() => handleFetchUrlMetadata(false)}
              style={{ padding: '10px 14px', color: '#1d4ed8', cursor: fetchingMeta ? 'not-allowed' : 'pointer', fontSize: '13px', fontWeight: 500 }}
            >
              {fetchingMetaMode === 'plain' ? '抓取全文中...' : '抓取全文'}
            </button>
            <button
              type="button"
              className="jade-btn-primary"
              disabled={fetchingMeta}
              onClick={() => handleFetchUrlMetadata(true)}
              style={{ padding: '10px 14px', cursor: fetchingMeta ? 'not-allowed' : 'pointer', fontSize: '13px', fontWeight: 500 }}
            >
              {fetchingMetaMode === 'ai' ? '抓取并归类中...' : '抓取全文 + AI 归类'}
            </button>
          </div>
          {metaNotice && (
            <div style={{ fontSize: '12px', color: metaNotice.type === 'ok' ? '#047857' : '#dc2626' }}>
              {metaNotice.text}
            </div>
          )}
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <input
              type="text"
              className="jade-input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="内容标题（必填）"
              required
              style={{ flex: 2, minWidth: '220px', padding: '10px 14px', fontSize: '14px' }}
            />
            <select
              aria-label="内容形式"
              className="jade-input"
              value={contentType}
              onChange={(e) => setContentType(e.target.value as ContentType)}
              style={{ padding: '10px 12px', fontSize: '14px' }}
            >
              <option value="article">文章</option>
              <option value="answer">精选回答</option>
              <option value="video">视频</option>
              <option value="idea">想法</option>
            </select>
            <select
              aria-label="展示方式"
              className="jade-input"
              value={displayMode}
              onChange={(e) => setDisplayMode(e.target.value as DisplayMode)}
              style={{ padding: '10px 12px', fontSize: '14px' }}
            >
              <option value="full_text">站内完整展示</option>
              <option value="link_only">版权受限 · 仅展示外链</option>
            </select>
          </div>
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <select
              aria-label="一级主域（单选）"
              className="jade-input"
              value={primaryCategoryId}
              onChange={(e) => setPrimaryCategoryId(e.target.value ? Number(e.target.value) : '')}
              style={{ flex: 1, minWidth: '210px', padding: '10px 12px', fontSize: '14px' }}
            >
              <option value="">选择唯一一级主域（思考第一属性）</option>
              {categories.map((cat, idx) => (
                <option key={cat.id} value={cat.id}>
                  0{idx + 1} · {cat.name}
                </option>
              ))}
            </select>
            <input
              type="text"
              className="jade-input"
              value={author}
              onChange={(e) => setAuthor(e.target.value)}
              placeholder="作者 / 来源（选填）"
              style={{ flex: 1, minWidth: '160px', padding: '10px 14px', fontSize: '14px' }}
            />
            <input
              type="text"
              className="jade-input"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              placeholder="小类标签（逗号分隔，如：东方智慧与心学实践, 决策科学与行为偏差）"
              style={{ flex: 2, minWidth: '220px', padding: '10px 14px', fontSize: '14px' }}
            />
          </div>
          <textarea
            rows={2}
            className="jade-input"
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            placeholder="内容介绍 / 推荐理由（建议说明：讨论什么问题、适合谁、为什么值得看；留空则自动截取正文）"
            style={{ padding: '10px 14px', fontSize: '14px', resize: 'vertical' }}
          />
          {selectedCategory && (
            <div style={{ fontSize: '12px', color: '#64748b' }}>
              提示：当前处于「{selectedCategory.name}」大类下，新创建的标签将自动归入该大类（之后可随时调整为多大类归属）。
            </div>
          )}
          <textarea
            rows={4}
            className="jade-input"
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder={
              displayMode === 'full_text'
                ? '粘贴或输入完整正文内容（必填）...'
                : '选填：可留空，或填写少量精彩节选/个人笔记...'
            }
            required={displayMode === 'full_text'}
            style={{ padding: '10px 14px', fontSize: '14px', resize: 'vertical' }}
          />
          {sourceUrl.trim() && (
            <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', color: '#475569', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={verifyUrlOnSave}
                onChange={(e) => setVerifyUrlOnSave(e.target.checked)}
              />
              <span>入库前校验原文链接可访问（拦截 404 或失效链接）</span>
            </label>
          )}
          <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
            <button
              type="submit"
              className="jade-btn-emerald"
              disabled={submitting}
              style={{ padding: '10px 22px' }}
            >
              {submitting ? '保存中...' : editingResource !== null ? '保存修改' : '保存到数据库'}
            </button>
            {editingResource !== null && (
              <button
                type="button"
                className="jade-btn"
                onClick={onCancelEdit}
                style={{ padding: '10px 16px' }}
              >
                取消编辑
              </button>
            )}
          </div>
        </form>
      )}
    </section>
  );
}
