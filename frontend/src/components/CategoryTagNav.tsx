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
}: CategoryTagNavProps) {
  const selectedCategory = categories.find((c) => c.id === selectedCategoryId) ?? null;
  const activeTagObj = selectedTag ? tags.find((t) => t.name === selectedTag) ?? null : null;

  return (
    <>
      {/* 第一层：六大核心主域导航（互斥单选） */}
      <section aria-labelledby="categories-heading" style={{ marginBottom: '20px' }}>
        <div style={{ marginBottom: '10px' }}>
          <h2 id="categories-heading" style={{ fontSize: '17px', margin: 0, color: '#0f172a' }}>
            1. 六大核心主域
          </h2>
          <div style={{ fontSize: '12px', color: '#64748b', marginTop: '2px' }}>
            物质与自然 → 文明与社会 → 财富与价值 → 思维与认知 → 身心与生命 → 精神与大道
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px' }}>
          <button
            type="button"
            className={`jade-cat-pill${selectedCategoryId === null ? ' is-active' : ''}`}
            aria-pressed={selectedCategoryId === null}
            onClick={() => onSelectCategory(null)}
            style={categoryButtonStyle(selectedCategoryId === null)}
          >
            全部主域
          </button>
          {categories.map((cat, idx) => (
            <button
              key={cat.id}
              type="button"
              className={`jade-cat-pill${selectedCategoryId === cat.id ? ' is-active' : ''}`}
              aria-pressed={selectedCategoryId === cat.id}
              onClick={() => onSelectCategory(cat.id)}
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

      {/* 第二层：二级领域标签导航 */}
      <section
        aria-labelledby="tags-heading"
        className="jade-surface"
        style={{ marginBottom: '22px', padding: '16px 18px', borderRadius: '14px' }}
      >
        <div style={{ marginBottom: '10px' }}>
          <h2 id="tags-heading" style={{ fontSize: '15px', margin: 0, color: '#0f172a' }}>
            2. {selectedCategory ? `「${selectedCategory.name}」下的二级领域标签` : '全部二级领域标签'}
          </h2>
          <div style={{ fontSize: '12px', color: '#64748b', marginTop: '2px' }}>
            点击任意标签可跨主域双向关联检索
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px', alignItems: 'center' }}>
          <button
            type="button"
            className={`jade-tag-pill${selectedTag === null ? ' is-active' : ''}`}
            aria-pressed={selectedTag === null}
            onClick={() => onSelectTag(null)}
            style={tagButtonStyle(selectedTag === null)}
          >
            全部标签
          </button>
          {tags.map((tagItem) => (
            <button
              key={tagItem.id}
              type="button"
              className={`jade-tag-pill${selectedTag === tagItem.name ? ' is-active' : ''}`}
              aria-pressed={selectedTag === tagItem.name}
              onClick={() => onSelectTag(tagItem.name)}
              title={tagItem.description || tagItem.name}
              style={tagButtonStyle(selectedTag === tagItem.name)}
            >
              #{tagItem.name} · {tagItem.resource_count}
            </button>
          ))}
        </div>

        {!loading && !loadError && tags.length === 0 && (
          <p style={{ color: '#64748b', fontSize: '13px', marginTop: '12px', marginBottom: 0 }}>
            当前主域下暂无标签。
          </p>
        )}

        {activeTagObj && activeTagObj.description && (
          <div className="jade-subcard" style={{ marginTop: '12px', padding: '9px 12px', fontSize: '12px', color: '#334155', lineHeight: 1.6 }}>
            <strong style={{ color: '#0f172a' }}>#{activeTagObj.name}：</strong>
            {activeTagObj.description}
          </div>
        )}
      </section>
    </>
  );
}
