import React, { useState } from 'react';
import type { BookmarkFilter, ReviewStatus, UserItem } from '../types';

interface HeaderBarProps {
  reviewStatusTab: ReviewStatus;
  pendingCount: number;
  onToggleReviewTab: () => void;
  bookmarkFilter: BookmarkFilter;
  bookmarkTotal: number;
  onToggleBookmarkTab: () => void;
  users: UserItem[];
  currentUserId: number | null;
  onSwitchUser: (userId: number) => void;
  onCreateUser: (username: string) => Promise<void>;
}

export function HeaderBar({
  reviewStatusTab,
  pendingCount,
  onToggleReviewTab,
  bookmarkFilter,
  bookmarkTotal,
  onToggleBookmarkTab,
  users,
  currentUserId,
  onSwitchUser,
  onCreateUser,
}: HeaderBarProps) {
  const [showNewUser, setShowNewUser] = useState(false);
  const [newUsername, setNewUsername] = useState('');
  const [switchingUser, setSwitchingUser] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newUsername.trim()) return;
    setSwitchingUser(true);
    try {
      await onCreateUser(newUsername.trim());
      setNewUsername('');
      setShowNewUser(false);
    } finally {
      setSwitchingUser(false);
    }
  };

  return (
    <>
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
        <h1 style={{ fontSize: '22px', fontWeight: 'bold', margin: 0, color: '#0f172a' }}>
          知识精选 · 从一个具体问题开始
        </h1>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="jade-btn"
            onClick={onToggleBookmarkTab}
            style={{
              fontSize: '12px',
              padding: '6px 11px',
              borderColor: bookmarkFilter !== 'none' ? 'rgba(16, 185, 129, 0.55)' : undefined,
              color: bookmarkFilter !== 'none' ? '#047857' : '#334155',
              fontWeight: bookmarkFilter !== 'none' ? 600 : 500,
            }}
          >
            {bookmarkFilter !== 'none' ? '← 返回全部精选' : `我的收藏清单（${bookmarkTotal}）`}
          </button>
          <button
            type="button"
            className="jade-btn"
            onClick={onToggleReviewTab}
            style={{
              fontSize: '12px',
              padding: '6px 11px',
              borderColor: reviewStatusTab === 'pending_review' ? 'rgba(217, 119, 6, 0.55)' : undefined,
              color: reviewStatusTab === 'pending_review' || pendingCount > 0 ? '#92400e' : '#334155',
              fontWeight: pendingCount > 0 || reviewStatusTab === 'pending_review' ? 600 : 500,
            }}
          >
            {reviewStatusTab === 'pending_review' ? '← 返回已发布精选' : `待核验队列（${pendingCount}）`}
          </button>
          <label style={{ fontSize: '13px', color: '#475569' }}>
            当前读者：
            <select
              aria-label="当前读者"
              className="jade-input"
              value={currentUserId ?? ''}
              onChange={(e) => onSwitchUser(Number(e.target.value))}
              style={{
                marginLeft: '6px',
                padding: '5px 8px',
                fontSize: '13px',
              }}
            >
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.display_name}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="jade-btn"
            onClick={() => setShowNewUser((prev) => !prev)}
            style={{
              fontSize: '12px',
              color: '#1d4ed8',
              padding: '6px 10px',
            }}
          >
            {showNewUser ? '取消' : '+ 新建/切换读者'}
          </button>
        </div>
      </header>

      {showNewUser && (
        <form onSubmit={handleSubmit} style={{ display: 'flex', gap: '8px', justifyContent: 'flex-end', marginBottom: '16px' }}>
          <input
            type="text"
            value={newUsername}
            onChange={(e) => setNewUsername(e.target.value)}
            placeholder="输入读者昵称（如：读者B）"
            style={{ padding: '6px 10px', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '13px' }}
          />
          <button
            type="submit"
            disabled={switchingUser}
            style={{
              padding: '6px 12px',
              backgroundColor: '#2563eb',
              color: '#fff',
              border: 'none',
              borderRadius: '6px',
              cursor: 'pointer',
              fontSize: '13px',
            }}
          >
            {switchingUser ? '切换中...' : '确认切换'}
          </button>
        </form>
      )}
    </>
  );
}
