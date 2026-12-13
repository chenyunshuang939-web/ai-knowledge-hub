import type { BookmarkFilter, ReviewStatus } from '../types';

interface HeaderBarProps {
  reviewStatusTab: ReviewStatus;
  pendingCount: number;
  onToggleReviewTab: () => void;
  bookmarkFilter: BookmarkFilter;
  bookmarkTotal: number;
  onToggleBookmarkTab: () => void;
}

export function HeaderBar({
  reviewStatusTab,
  pendingCount,
  onToggleReviewTab,
  bookmarkFilter,
  bookmarkTotal,
  onToggleBookmarkTab,
}: HeaderBarProps) {
  const showPendingButton = pendingCount > 0 || reviewStatusTab === 'pending_review';

  return (
    <header
      className="jade-panel"
      style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: '12px',
        marginBottom: '24px',
        padding: '14px 18px',
      }}
    >
      <div>
        <h1 style={{ fontSize: '21px', fontWeight: 700, margin: 0, color: '#0f172a' }}>
          知识精选 · 个人认知与实践知识库
        </h1>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
        <button
          type="button"
          className="jade-btn"
          onClick={onToggleBookmarkTab}
          style={{
            fontSize: '12px',
            padding: '6px 12px',
            borderColor: bookmarkFilter !== 'none' ? 'rgba(16, 185, 129, 0.55)' : undefined,
            color: bookmarkFilter !== 'none' ? '#047857' : '#334155',
            fontWeight: bookmarkFilter !== 'none' ? 600 : 500,
          }}
        >
          {bookmarkFilter !== 'none' ? '← 返回全部精选' : `我的收藏与笔记（${bookmarkTotal}）`}
        </button>
        {showPendingButton && (
          <button
            type="button"
            className="jade-btn"
            onClick={onToggleReviewTab}
            style={{
              fontSize: '12px',
              padding: '6px 12px',
              borderColor: 'rgba(217, 119, 6, 0.55)',
              color: '#92400e',
              fontWeight: 600,
            }}
          >
            {reviewStatusTab === 'pending_review' ? '← 返回已发布精选' : `待核验队列（${pendingCount}）`}
          </button>
        )}
      </div>
    </header>
  );
}
