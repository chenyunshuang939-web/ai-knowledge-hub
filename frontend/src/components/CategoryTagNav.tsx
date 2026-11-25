import React, { useState } from 'react';
import { categoryButtonStyle, tagButtonStyle } from '../styles';
import type { CategoryItem, TagItem } from '../types';

interface CategoryTagNavProps {
  categories: CategoryItem[];
  tags: TagItem[];
  selectedCategoryId: number | null;
  selectedTag: string | null;
  loading: boolean;
  loadError: string;
  onSelectCategory: (categoryId: number | null) => void;
  onSelectTag: (tagName: string | null) => void;
  onCreateCategory: (name: string) => Promise<void>;
  onCreateTag: (payload: { name: string; description: string; category_ids: number[] }) => Promise<void>;
  onSaveTagCategories: (tagId: number, categoryIds: number[]) => Promise<void>;
  onSaveTagDescription: (tagId: number, description: string) => Promise<void>;
}

export function CategoryTagNav({
  categories,
  tags,
  selectedCategoryId,
  selectedTag,
  loading,
  loadError,
  onSelectCategory,
  onSelectTag,
  onCreateCategory,
  onCreateTag,
  onSaveTagCategories,
  onSaveTagDescription,
}: CategoryTagNavProps) {
  const [showNewCategory, setShowNewCategory] = useState(false);
  const [newCategoryName, setNewCategoryName] = useState('');
  const [creatingCategory, setCreatingCategory] = useState(false);

  const [editingTagId, setEditingTagId] = useState<number | null>(null);
  const [editingCategoryIds, setEditingCategoryIds] = useState<number[]>([]);
  const [savingTagCategories, setSavingTagCategories] = useState(false);
  const [editingTagDescId, setEditingTagDescId] = useState<number | null>(null);
  const [tagDescInput, setTagDescInput] = useState('');
  const [savingTagDesc, setSavingTagDesc] = useState(false);

  const [showNewTag, setShowNewTag] = useState(false);
  const [newTagName, setNewTagName] = useState('');
  const [newTagDesc, setNewTagDesc] = useState('');
  const [newTagCategoryIds, setNewTagCategoryIds] = useState<number[]>([]);
  const [creatingTag, setCreatingTag] = useState(false);
  const [hideEmptyTags, setHideEmptyTags] = useState(false);

  const selectedCategory = categories.find((c) => c.id === selectedCategoryId) ?? null;
  const activeTagObj = selectedTag ? tags.find((t) => t.name === selectedTag) ?? null : null;

  const toggleIdInList = (list: number[], id: number) =>
    list.includes(id) ? list.filter((item) => item !== id) : [...list, id];

  const handleSelectCategory = (categoryId: number | null) => {
    setEditingTagId(null);
    setEditingTagDescId(null);
    onSelectCategory(categoryId);
  };

  const handleSelectTag = (tagName: string | null) => {
    setEditingTagId(null);
    setEditingTagDescId(null);
    onSelectTag(tagName);
  };

  const handleCreateCategorySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCategoryName.trim()) return;
    setCreatingCategory(true);
    try {
      await onCreateCategory(newCategoryName.trim());
      setNewCategoryName('');
      setShowNewCategory(false);
    } finally {
      setCreatingCategory(false);
    }
  };

  const handleOpenNewTag = () => {
    setShowNewTag((prev) => {
      const next = !prev;
      if (next) {
        setNewTagCategoryIds(selectedCategoryId !== null ? [selectedCategoryId] : []);
      }
      return next;
    });
  };

  const handleCreateTagSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTagName.trim()) return;
    setCreatingTag(true);
    try {
      await onCreateTag({
        name: newTagName.trim(),
        description: newTagDesc.trim(),
        category_ids: newTagCategoryIds,
      });
      setNewTagName('');
      setNewTagDesc('');
      setNewTagCategoryIds([]);
      setShowNewTag(false);
    } finally {
      setCreatingTag(false);
    }
  };

  const handleSaveCategoriesSubmit = async () => {
    if (editingTagId === null) return;
    setSavingTagCategories(true);
    try {
      await onSaveTagCategories(editingTagId, editingCategoryIds);
      setEditingTagId(null);
    } finally {
      setSavingTagCategories(false);
    }
  };

  const handleSaveDescSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (editingTagDescId === null) return;
    setSavingTagDesc(true);
    try {
      await onSaveTagDescription(editingTagDescId, tagDescInput.trim());
      setEditingTagDescId(null);
    } finally {
      setSavingTagDesc(false);
    }
  };

  return (
    <>
      {/* 第一层：自我完善六阶大类导航 */}
      <section aria-labelledby="categories-heading" style={{ marginBottom: '20px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', flexWrap: 'wrap', gap: '8px' }}>
          <div>
            <h2 id="categories-heading" style={{ fontSize: '18px', margin: 0 }}>
              1. 自我完善阶梯（从格物到悟道）
            </h2>
            <div style={{ fontSize: '12px', color: '#64748b', marginTop: '2px' }}>
              从认识世界底层规律，到稳住内在心智、建立决策框架、洞察社会财富、落地人生工程，最终安顿生命意义
            </div>
          </div>
          <button
            type="button"
            className="jade-btn"
            onClick={() => setShowNewCategory((prev) => !prev)}
            style={{
              fontSize: '12px',
              color: '#1d4ed8',
              padding: '5px 11px',
            }}
          >
            {showNewCategory ? '取消' : '+ 新建大类'}
          </button>
        </div>

        {showNewCategory && (
          <form onSubmit={handleCreateCategorySubmit} style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
            <input
              type="text"
              className="jade-input"
              value={newCategoryName}
              onChange={(e) => setNewCategoryName(e.target.value)}
              placeholder="输入新大类名称，如：格物 · 复杂系统"
              style={{ flex: 1, maxWidth: '280px', padding: '8px 12px', fontSize: '14px' }}
            />
            <button
              type="submit"
              className="jade-btn-primary"
              disabled={creatingCategory}
              style={{ padding: '8px 14px', fontSize: '13px' }}
            >
              {creatingCategory ? '创建中...' : '确认创建'}
            </button>
          </form>
        )}

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px' }}>
          <button
            type="button"
            className={`jade-cat-pill${selectedCategoryId === null ? ' is-active' : ''}`}
            aria-pressed={selectedCategoryId === null}
            onClick={() => handleSelectCategory(null)}
            style={categoryButtonStyle(selectedCategoryId === null)}
          >
            全部阶梯
          </button>
          {categories.map((cat, idx) => (
            <button
              key={cat.id}
              type="button"
              className={`jade-cat-pill${selectedCategoryId === cat.id ? ' is-active' : ''}`}
              aria-pressed={selectedCategoryId === cat.id}
              onClick={() => handleSelectCategory(cat.id)}
              title={cat.description || cat.name}
              style={categoryButtonStyle(selectedCategoryId === cat.id)}
            >
              <span style={{ opacity: 0.65, fontSize: '11px', fontWeight: 600 }}>0{idx + 1}</span>
              <span>{cat.name}</span>
              <span style={{ opacity: 0.72, fontSize: '12px' }}>· {cat.resource_count}</span>
            </button>
          ))}
        </div>

        {selectedCategory && selectedCategory.description && (
          <div className="jade-subcard" style={{ marginTop: '12px', padding: '10px 14px', fontSize: '13px', color: '#334155', lineHeight: 1.6 }}>
            <strong style={{ color: '#0f172a' }}>{selectedCategory.name}：</strong>
            {selectedCategory.description}
          </div>
        )}
      </section>

      {/* 第二层：细分标签导航 */}
      <section
        aria-labelledby="tags-heading"
        className="jade-surface"
        style={{ marginBottom: '24px', padding: '18px', borderRadius: '14px' }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', flexWrap: 'wrap', gap: '8px' }}>
          <div>
            <h2 id="tags-heading" style={{ fontSize: '16px', margin: 0 }}>
              2. {selectedCategory ? `「${selectedCategory.name}」下的交叉脉络标签` : '全部核心主题与场景标签'}
            </h2>
            <div style={{ fontSize: '12px', color: '#64748b', marginTop: '2px' }}>
              纵向核心主题 + 横向状态/形态交叉索引（点击任意标签可跨阶梯聚焦）
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '4px', fontSize: '12px', color: '#475569', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={hideEmptyTags}
                onChange={(e) => setHideEmptyTags(e.target.checked)}
              />
              <span>隐藏空标签</span>
            </label>
            <button
              type="button"
              onClick={handleOpenNewTag}
              style={{ fontSize: '12px', color: '#2563eb', background: '#fff', border: '1px solid #bfdbfe', borderRadius: '8px', padding: '4px 10px', cursor: 'pointer' }}
            >
              {showNewTag ? '取消' : '+ 新建标签'}
            </button>
          </div>
        </div>

        {showNewTag && (
          <form onSubmit={handleCreateTagSubmit} style={{ marginBottom: '12px', padding: '12px', backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #cbd5e1', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <input
                type="text"
                value={newTagName}
                onChange={(e) => setNewTagName(e.target.value)}
                placeholder="标签名称（如：佛学、Python）"
                required
                style={{ flex: 1, minWidth: '160px', padding: '7px 10px', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '13px' }}
              />
              <input
                type="text"
                value={newTagDesc}
                onChange={(e) => setNewTagDesc(e.target.value)}
                placeholder="一句话定义（选填）"
                style={{ flex: 2, minWidth: '220px', padding: '7px 10px', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '13px' }}
              />
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px', alignItems: 'center', fontSize: '12px', color: '#334155' }}>
              <span>归属大类（可多选）：</span>
              {categories.map((cat) => (
                <label key={cat.id} style={{ display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={newTagCategoryIds.includes(cat.id)}
                    onChange={() => setNewTagCategoryIds((prev) => toggleIdInList(prev, cat.id))}
                  />
                  <span>{cat.name}</span>
                </label>
              ))}
            </div>
            <button
              type="submit"
              disabled={creatingTag}
              style={{ alignSelf: 'flex-start', padding: '6px 14px', backgroundColor: '#2563eb', color: '#fff', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '12px' }}
            >
              {creatingTag ? '创建中...' : '创建标签'}
            </button>
          </form>
        )}

        {(() => {
          const visibleTags = tags.filter(
            (tagItem) => !hideEmptyTags || tagItem.resource_count > 0 || selectedTag === tagItem.name
          );
          const themeTags = visibleTags.filter(
            (t) => !t.description.startsWith('【状态】') && !t.description.startsWith('【形态】')
          );
          const crossTags = visibleTags.filter(
            (t) => t.description.startsWith('【状态】') || t.description.startsWith('【形态】')
          );
          return (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px', alignItems: 'center' }}>
                <button
                  type="button"
                  className={`jade-tag-pill${selectedTag === null ? ' is-active' : ''}`}
                  aria-pressed={selectedTag === null}
                  onClick={() => handleSelectTag(null)}
                  style={tagButtonStyle(selectedTag === null)}
                >
                  全部标签
                </button>
                {themeTags.map((tagItem) => (
                  <button
                    key={tagItem.id}
                    type="button"
                    className={`jade-tag-pill${selectedTag === tagItem.name ? ' is-active' : ''}`}
                    aria-pressed={selectedTag === tagItem.name}
                    onClick={() => handleSelectTag(tagItem.name)}
                    title={tagItem.description || tagItem.name}
                    style={tagButtonStyle(selectedTag === tagItem.name)}
                  >
                    #{tagItem.name} · {tagItem.resource_count}
                    {tagItem.category_names.length === 0 && (
                      <span style={{ marginLeft: '6px', fontSize: '11px', opacity: 0.75 }}>(未归类)</span>
                    )}
                  </button>
                ))}
              </div>
              {crossTags.length > 0 && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center', paddingTop: '10px', borderTop: '1px dashed rgba(148, 163, 184, 0.35)' }}>
                  <span style={{ fontSize: '12px', color: '#475569', fontWeight: 600 }}>状态与形态交叉：</span>
                  {crossTags.map((tagItem) => (
                    <button
                      key={tagItem.id}
                      type="button"
                      className={`jade-tag-chip${selectedTag === tagItem.name ? ' is-active' : ''}`}
                      aria-pressed={selectedTag === tagItem.name}
                      onClick={() => handleSelectTag(tagItem.name)}
                      title={tagItem.description || tagItem.name}
                      style={{ ...tagButtonStyle(selectedTag === tagItem.name), cursor: 'pointer' }}
                    >
                      #{tagItem.name} · {tagItem.resource_count}
                    </button>
                  ))}
                </div>
              )}
            </div>
          );
        })()}

        {!loading && !loadError && tags.length === 0 && (
          <p style={{ color: '#64748b', fontSize: '13px', marginTop: '12px', marginBottom: 0 }}>
            {selectedCategory
              ? `「${selectedCategory.name}」下还没有标签。你可以切换到“全部大类”为已有标签分配归属，或在当前大类下直接收录新内容。`
              : '还没有标签。收录内容时，可以先添加“数学”“注意力管理”“拖延”等具体标签。'}
          </p>
        )}

        {activeTagObj && (
          <div style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid #e2e8f0', fontSize: '13px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
              <div>
                <span style={{ color: '#475569' }}>标签定义：</span>
                <span style={{ color: activeTagObj.description ? '#1e293b' : '#94a3b8' }}>
                  {activeTagObj.description || '暂无一句话定义，可点击右侧补充'}
                </span>
              </div>
              {editingTagDescId !== activeTagObj.id && (
                <button
                  type="button"
                  onClick={() => {
                    setEditingTagDescId(activeTagObj.id);
                    setTagDescInput(activeTagObj.description);
                  }}
                  style={{ fontSize: '12px', color: '#475569', background: '#fff', border: '1px solid #cbd5e1', borderRadius: '6px', padding: '3px 10px', cursor: 'pointer' }}
                >
                  编辑标签定义
                </button>
              )}
            </div>

            {editingTagDescId === activeTagObj.id && (
              <form onSubmit={handleSaveDescSubmit} style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                <input
                  type="text"
                  value={tagDescInput}
                  onChange={(e) => setTagDescInput(e.target.value)}
                  placeholder="用一句话定义这个标签关注什么问题..."
                  style={{ flex: 1, minWidth: '220px', padding: '6px 10px', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '13px' }}
                />
                <button
                  type="submit"
                  disabled={savingTagDesc}
                  style={{ padding: '6px 12px', backgroundColor: '#2563eb', color: '#fff', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '12px' }}
                >
                  {savingTagDesc ? '保存中...' : '保存定义'}
                </button>
                <button
                  type="button"
                  onClick={() => setEditingTagDescId(null)}
                  style={{ padding: '6px 12px', backgroundColor: '#e2e8f0', color: '#334155', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '12px' }}
                >
                  取消
                </button>
              </form>
            )}

            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
              <div>
                <span style={{ color: '#475569' }}>
                  标签 <strong>#{activeTagObj.name}</strong> 当前所属大类：
                </span>
                {activeTagObj.category_names.length > 0 ? (
                  activeTagObj.category_names.map((name) => (
                    <span
                      key={name}
                      className="jade-tag-chip"
                      style={{ marginLeft: '6px', color: '#1e3a8a' }}
                    >
                      {name}
                    </span>
                  ))
                ) : (
                  <span style={{ color: '#94a3b8', marginLeft: '6px' }}>暂未归属任何大类</span>
                )}
              </div>
              {editingTagId !== activeTagObj.id && (
                <button
                  type="button"
                  onClick={() => {
                    setEditingTagId(activeTagObj.id);
                    setEditingCategoryIds(activeTagObj.category_ids);
                  }}
                  style={{ fontSize: '12px', color: '#2563eb', background: '#fff', border: '1px solid #bfdbfe', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer' }}
                >
                  设置所属大类
                </button>
              )}
            </div>

            {editingTagId === activeTagObj.id && (
              <div style={{ marginTop: '10px', padding: '12px', backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #cbd5e1' }}>
                <div style={{ marginBottom: '8px', fontWeight: 500, color: '#334155' }}>
                  勾选「#{activeTagObj.name}」所属的大类（可多选）：
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '12px', marginBottom: '10px' }}>
                  {categories.map((cat) => (
                    <label key={cat.id} style={{ display: 'flex', alignItems: 'center', gap: '4px', cursor: 'pointer' }}>
                      <input
                        type="checkbox"
                        checked={editingCategoryIds.includes(cat.id)}
                        onChange={() => setEditingCategoryIds((prev) => toggleIdInList(prev, cat.id))}
                      />
                      <span>{cat.name}</span>
                    </label>
                  ))}
                </div>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <button
                    type="button"
                    disabled={savingTagCategories}
                    onClick={handleSaveCategoriesSubmit}
                    style={{ padding: '6px 14px', backgroundColor: '#2563eb', color: '#fff', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '12px' }}
                  >
                    {savingTagCategories ? '保存中...' : '保存归属'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingTagId(null)}
                    style={{ padding: '6px 14px', backgroundColor: '#e2e8f0', color: '#334155', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '12px' }}
                  >
                    取消
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    </>
  );
}
