import { CONTENT_TYPE_LABELS } from '../api';
import { tagButtonStyle } from '../styles';
import type {
  BookmarkCounts,
  BookmarkFilter,
  BookmarkStatus,
  CategoryItem,
  ResourceItem,
  ReviewStatus,
} from '../types';
import { StarRatingControl } from './StarRatingControl';

interface ResourceListProps {
  reviewStatusTab: ReviewStatus;
  onBackToPublished: () => void;
  bookmarkFilter: BookmarkFilter;
  bookmarkCounts: BookmarkCounts;
  onChangeBookmarkFilter: (filter: BookmarkFilter) => void;
  selectedCategory: CategoryItem | null;
  selectedTag: string | null;
  appliedQuery: string;
  loading: boolean;
  loadError: string;
  resources: ResourceItem[];
  sortBy: 'latest' | 'rating';
  onChangeSort: (sort: 'latest' | 'rating') => void;
  currentUserId: number | null;
  ratingLoadingId: number | null;
  bookmarkLoadingId: number | null;
  approvingId: number | null;
  onCardTagClick: (tag: string) => void;
  onRateResource: (resourceId: number, score: number) => void;
  onClearRating: (resourceId: number) => void;
  onUpsertBookmark: (resourceId: number, status: BookmarkStatus, note: string) => Promise<void>;
  onRemoveBookmark: (resourceId: number) => Promise<void>;
  onOpenModal: (item: ResourceItem) => void;
  onApproveResource: (id: number) => void;
  onEditResource: (item: ResourceItem) => void;
  onDeleteResource: (id: number) => void;
}

export function ResourceList({
  reviewStatusTab,
  onBackToPublished,
  bookmarkFilter,
  bookmarkCounts,
  onChangeBookmarkFilter,
  selectedCategory,
  selectedTag,
  appliedQuery,
  loading,
  loadError,
  resources,
  sortBy,
  onChangeSort,
  currentUserId,
  ratingLoadingId,
  bookmarkLoadingId,
  approvingId,
  onCardTagClick,
  onRateResource,
  onClearRating,
  onUpsertBookmark,
  onRemoveBookmark,
  onOpenModal,
  onApproveResource,
  onEditResource,
  onDeleteResource,
}: ResourceListProps) {
  return (
    <section>
      {bookmarkFilter !== 'none' && (
        <div style={{ padding: '12px 16px', backgroundColor: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: '10px', marginBottom: '14px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '13px', fontWeight: 600, color: '#065f46' }}>我的收藏清单：</span>
            {(
              [
                { key: 'all', label: `全部（${bookmarkCounts.total}）` },
                { key: 'to_read', label: `想看（${bookmarkCounts.to_read}）` },
                { key: 'done', label: `已读·已实践（${bookmarkCounts.done}）` },
              ] as const
            ).map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => onChangeBookmarkFilter(tab.key)}
                style={{
                  fontSize: '12px',
                  padding: '4px 10px',
                  borderRadius: '999px',
                  cursor: 'pointer',
                  border: bookmarkFilter === tab.key ? '1px solid #059669' : '1px solid #a7f3d0',
                  backgroundColor: bookmarkFilter === tab.key ? '#059669' : '#fff',
                  color: bookmarkFilter === tab.key ? '#fff' : '#065f46',
                  fontWeight: bookmarkFilter === tab.key ? 600 : 400,
                }}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => onChangeBookmarkFilter('none')}
            style={{ fontSize: '12px', padding: '5px 10px', borderRadius: '6px', border: '1px solid #059669', backgroundColor: '#fff', color: '#047857', cursor: 'pointer' }}
          >
            返回全部精选
          </button>
        </div>
      )}

      {reviewStatusTab === 'pending_review' && (
        <div style={{ padding: '12px 16px', backgroundColor: '#fffbeb', border: '1px solid #fde68a', borderRadius: '10px', marginBottom: '14px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
          <div style={{ fontSize: '13px', color: '#92400e' }}>
            当前处于<strong>待核验队列</strong>：外部工作流（n8n / Dify）或草稿收录的内容会先进入这里，点击「核验发布」后才会出现在公开精选与分类统计中。
          </div>
          <button
            type="button"
            onClick={onBackToPublished}
            style={{ fontSize: '12px', padding: '5px 10px', borderRadius: '6px', border: '1px solid #d97706', backgroundColor: '#fff', color: '#92400e', cursor: 'pointer' }}
          >
            返回已发布精选
          </button>
        </div>
      )}

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px', marginBottom: '14px' }}>
        <h2 style={{ fontSize: '16px', fontWeight: '600', margin: 0 }}>
          {bookmarkFilter !== 'none'
            ? '我的收藏清单 · '
            : reviewStatusTab === 'pending_review'
              ? '待核验队列 · '
              : ''}
          {selectedCategory ? selectedCategory.name : '全部大类'}
          {selectedTag ? ` / #${selectedTag}` : ''}
          （{loading ? '加载中...' : resources.length}）
        </h2>
        <div style={{ display: 'flex', gap: '6px', alignItems: 'center', fontSize: '12px' }}>
          <span style={{ color: '#64748b' }}>排序：</span>
          <button
            type="button"
            onClick={() => onChangeSort('latest')}
            style={{ padding: '4px 10px', borderRadius: '6px', border: '1px solid #cbd5e1', cursor: 'pointer', backgroundColor: sortBy === 'latest' ? '#0f172a' : '#fff', color: sortBy === 'latest' ? '#fff' : '#334155' }}
          >
            最新收录
          </button>
          <button
            type="button"
            onClick={() => onChangeSort('rating')}
            style={{ padding: '4px 10px', borderRadius: '6px', border: '1px solid #cbd5e1', cursor: 'pointer', backgroundColor: sortBy === 'rating' ? '#0f172a' : '#fff', color: sortBy === 'rating' ? '#fff' : '#334155' }}
          >
            评分最高
          </button>
        </div>
      </div>

      {appliedQuery && <p style={{ fontSize: '13px', marginBottom: '12px' }}>搜索关键词：{appliedQuery}</p>}

      {resources.length === 0 && !loading && !loadError ? (
        <div className="jade-panel" style={{ textAlign: 'center', padding: '40px', color: '#64748b' }}>
          当前条件下没有内容。你可以切换大类或标签，或展开上方收录表单添加内容。
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '18px' }}>
          {resources.map((item) => (
            <div
              key={item.id}
              className="jade-card"
              style={{ padding: '18px', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', marginBottom: '8px', flexWrap: 'wrap' }}>
                  <div style={{ display: 'flex', gap: '6px', alignItems: 'center', flexWrap: 'wrap' }}>
                    <span style={{ fontSize: '11px', padding: '2px 8px', borderRadius: '6px', backgroundColor: '#f1f5f9', color: '#334155', fontWeight: 500 }}>
                      {CONTENT_TYPE_LABELS[item.content_type] ?? item.content_type}
                    </span>
                    {item.primary_category_name && (
                      <span style={{ fontSize: '11px', padding: '2px 8px', borderRadius: '6px', backgroundColor: 'rgba(219, 234, 254, 0.72)', color: '#1e40af', fontWeight: 500 }}>
                        {item.primary_category_name}
                      </span>
                    )}
                    {item.curation_source !== 'manual' && (
                      <span style={{ fontSize: '11px', padding: '2px 8px', borderRadius: '6px', backgroundColor: '#ede9fe', color: '#5b21b6', fontWeight: 500 }}>
                        {item.curation_source === 'workflow' ? '工作流采集' : 'AI 草稿'}
                      </span>
                    )}
                    {item.review_status === 'pending_review' && (
                      <span style={{ fontSize: '11px', padding: '2px 8px', borderRadius: '6px', backgroundColor: '#fef3c7', color: '#92400e', fontWeight: 600 }}>
                        待核验
                      </span>
                    )}
                  </div>
                  <span style={{ fontSize: '11px', padding: '2px 8px', borderRadius: '6px', backgroundColor: item.display_mode === 'link_only' ? '#fef3c7' : '#dcfce7', color: item.display_mode === 'link_only' ? '#92400e' : '#166534' }}>
                    {item.display_mode === 'link_only' ? '版权外链' : '站内全文'}
                  </span>
                </div>
                <h3 style={{ fontSize: '16px', fontWeight: '600', margin: '0 0 6px 0', color: '#111827' }}>{item.title}</h3>
                {item.author && (
                  <div style={{ fontSize: '12px', color: '#64748b', marginBottom: '8px' }}>作者/来源：{item.author}</div>
                )}
                <p style={{ fontSize: '13px', color: '#4b5563', lineHeight: '1.5', margin: '0 0 12px 0' }}>{item.summary}</p>
              </div>

              <div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginBottom: '10px' }}>
                  {item.tags.map((tag, idx) => (
                    <button
                      type="button"
                      key={idx}
                      className={`jade-tag-chip${selectedTag === tag ? ' is-active' : ''}`}
                      aria-pressed={selectedTag === tag}
                      onClick={() => onCardTagClick(tag)}
                      style={{ ...tagButtonStyle(selectedTag === tag), cursor: 'pointer' }}
                    >
                      #{tag}
                    </button>
                  ))}
                </div>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '6px', marginBottom: '8px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                    {item.bookmark_status === null ? (
                      <button
                        type="button"
                        disabled={bookmarkLoadingId === item.id || currentUserId === null}
                        onClick={() => onUpsertBookmark(item.id, 'to_read', item.bookmark_note)}
                        style={{ fontSize: '12px', padding: '3px 9px', borderRadius: '6px', border: '1px solid #cbd5e1', backgroundColor: '#fff', color: '#475569', cursor: 'pointer' }}
                      >
                        + 收藏想看
                      </button>
                    ) : (
                      <>
                        <button
                          type="button"
                          disabled={bookmarkLoadingId === item.id || currentUserId === null}
                          onClick={() =>
                            onUpsertBookmark(
                              item.id,
                              item.bookmark_status === 'done' ? 'to_read' : 'done',
                              item.bookmark_note
                            )
                          }
                          style={{
                            fontSize: '12px',
                            padding: '3px 9px',
                            borderRadius: '6px',
                            cursor: 'pointer',
                            fontWeight: 600,
                            border: item.bookmark_status === 'done' ? '1px solid #86efac' : '1px solid #93c5fd',
                            backgroundColor: item.bookmark_status === 'done' ? '#dcfce7' : '#eff6ff',
                            color: item.bookmark_status === 'done' ? '#166534' : '#1d4ed8',
                          }}
                        >
                          {item.bookmark_status === 'done' ? '✅ 已读·已实践' : '📌 想看 · 点此打卡'}
                        </button>
                        <button
                          type="button"
                          disabled={bookmarkLoadingId === item.id || currentUserId === null}
                          onClick={() => onRemoveBookmark(item.id)}
                          style={{ fontSize: '11px', color: '#64748b', background: 'none', border: 'none', cursor: 'pointer', padding: '0 2px', textDecoration: 'underline' }}
                        >
                          取消收藏
                        </button>
                      </>
                    )}
                  </div>
                </div>
                {item.bookmark_note && (
                  <div style={{ marginBottom: '8px', padding: '6px 10px', backgroundColor: '#f0fdf4', borderLeft: '3px solid #10b981', borderRadius: '4px', fontSize: '12px', color: '#065f46' }}>
                    实践笔记：{item.bookmark_note}
                  </div>
                )}
                <div className="jade-subcard" style={{ marginBottom: '10px', padding: '8px 10px' }}>
                  <StarRatingControl
                    item={item}
                    disabled={ratingLoadingId === item.id || currentUserId === null}
                    onRate={(score) => onRateResource(item.id, score)}
                    onClear={() => onClearRating(item.id)}
                    compact
                  />
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: '1px solid #f3f4f6', paddingTop: '10px' }}>
                  <span style={{ fontSize: '11px', color: '#9ca3af' }}>
                    {item.created_at} · 评论 {item.comment_count}
                  </span>
                  <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                    {item.source_url && (
                      <a
                        href={item.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        style={{ fontSize: '12px', color: '#059669', textDecoration: 'none', fontWeight: 500 }}
                      >
                        原文 ↗
                      </a>
                    )}
                    <button
                      type="button"
                      onClick={() => onOpenModal(item)}
                      style={{ fontSize: '12px', color: '#2563eb', background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                    >
                      {item.display_mode === 'full_text' ? '阅读全文' : item.content ? '站内阅读' : '查看详情'}
                    </button>
                    {item.review_status === 'pending_review' && (
                      <button
                        type="button"
                        disabled={approvingId === item.id}
                        onClick={() => onApproveResource(item.id)}
                        style={{ fontSize: '12px', color: '#047857', background: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: '6px', cursor: 'pointer', padding: '2px 8px', fontWeight: 600 }}
                      >
                        {approvingId === item.id ? '发布中...' : '核验发布'}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => onEditResource(item)}
                      style={{ fontSize: '12px', color: '#475569', background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                    >
                      编辑
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteResource(item.id)}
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
  );
}
