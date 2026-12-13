import React, { useState } from 'react';
import { CONTENT_TYPE_LABELS } from '../api';
import type { BookmarkStatus, ResourceItem } from '../types';
import { buildResourceShareUrl } from '../urlState';
import { MarkdownRenderer } from './MarkdownRenderer';
import { StarRatingControl } from './StarRatingControl';

interface ReadingModalProps {
  item: ResourceItem;
  currentUserId: number | null;
  ratingLoading: boolean;
  bookmarkLoading: boolean;
  approving: boolean;
  onClose: () => void;
  onApprove: (id: number) => void;
  onEdit: (item: ResourceItem) => void;
  onRate: (resourceId: number, score: number) => void;
  onClearRating: (resourceId: number) => void;
  onUpsertBookmark: (resourceId: number, status: BookmarkStatus, note: string) => Promise<void>;
  onRemoveBookmark: (resourceId: number) => Promise<void>;
}

export function ReadingModal({
  item,
  currentUserId,
  ratingLoading,
  bookmarkLoading,
  approving,
  onClose,
  onApprove,
  onEdit,
  onRate,
  onClearRating,
  onUpsertBookmark,
  onRemoveBookmark,
}: ReadingModalProps) {
  const [noteInput, setNoteInput] = useState(() => item.bookmark_note);
  const [copiedLink, setCopiedLink] = useState(false);
  const [bookmarkSavedNotice, setBookmarkSavedNotice] = useState('');

  const handleCopyShareLink = async () => {
    const shareUrl = buildResourceShareUrl(item.id);
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2000);
    } catch {
      window.prompt('复制以下直达链接：', shareUrl);
    }
  };

  const handleBookmarkStatusClick = async (nextStatus: BookmarkStatus) => {
    if (currentUserId === null) return;
    setBookmarkSavedNotice('');
    await onUpsertBookmark(item.id, nextStatus, noteInput);
    setBookmarkSavedNotice(nextStatus === 'done' ? '已打卡为「已读·已实践」' : '已加入「想看清单」');
  };

  const handleBookmarkClearClick = async () => {
    if (currentUserId === null) return;
    setBookmarkSavedNotice('');
    await onRemoveBookmark(item.id);
    setNoteInput('');
    setBookmarkSavedNotice('已从个人收藏移除');
  };

  const handleSaveNoteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (currentUserId === null) return;
    const targetStatus: BookmarkStatus = item.bookmark_status ?? 'done';
    setBookmarkSavedNotice('');
    await onUpsertBookmark(item.id, targetStatus, noteInput);
    setBookmarkSavedNotice('个人实践笔记与状态已保存');
  };

  return (
    <div
      onClick={onClose}
      className="jade-modal-backdrop"
      style={{ position: 'fixed', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '20px', zIndex: 50 }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="jade-modal"
        style={{ maxWidth: '700px', width: '100%', maxHeight: '82vh', overflowY: 'auto', padding: '26px' }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}>
          <div>
            <div style={{ display: 'flex', gap: '8px', marginBottom: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
              <span style={{ fontSize: '12px', padding: '2px 8px', borderRadius: '6px', backgroundColor: '#f1f5f9', color: '#334155', fontWeight: 500 }}>
                {CONTENT_TYPE_LABELS[item.content_type] ?? item.content_type}
              </span>
              {item.primary_category_name && (
                <span style={{ fontSize: '12px', padding: '2px 9px', borderRadius: '6px', backgroundColor: 'rgba(219, 234, 254, 0.75)', color: '#1e40af', fontWeight: 500 }}>
                  主域：{item.primary_category_name}
                </span>
              )}
              <span style={{ fontSize: '12px', padding: '2px 8px', borderRadius: '6px', backgroundColor: item.display_mode === 'link_only' ? '#fef3c7' : '#dcfce7', color: item.display_mode === 'link_only' ? '#92400e' : '#166534' }}>
                {item.display_mode === 'link_only' ? '版权受限 · 外链原文' : '站内完整阅读'}
              </span>
              {item.review_status === 'pending_review' && (
                <span style={{ fontSize: '12px', padding: '2px 8px', borderRadius: '6px', backgroundColor: '#fef3c7', color: '#92400e', fontWeight: 600 }}>
                  待核验草稿
                </span>
              )}
              {item.author && <span style={{ fontSize: '12px', color: '#64748b' }}>作者/来源：{item.author}</span>}
            </div>
            <h2 style={{ margin: 0, fontSize: '20px', color: '#0f172a' }}>{item.title}</h2>
          </div>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={handleCopyShareLink}
              style={{ fontSize: '12px', color: copiedLink ? '#047857' : '#1d4ed8', background: copiedLink ? '#ecfdf5' : '#eff6ff', border: '1px solid #bfdbfe', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer' }}
            >
              {copiedLink ? '✓ 已复制链接' : '复制直达链接'}
            </button>
            {item.review_status === 'pending_review' && (
              <button
                type="button"
                disabled={approving}
                onClick={() => onApprove(item.id)}
                style={{ fontSize: '12px', color: '#fff', background: '#059669', border: 'none', borderRadius: '6px', padding: '5px 12px', cursor: 'pointer', fontWeight: 600 }}
              >
                {approving ? '发布中...' : '核验发布'}
              </button>
            )}
            <button
              type="button"
              onClick={() => onEdit(item)}
              style={{ fontSize: '12px', color: '#334155', background: '#f1f5f9', border: '1px solid #cbd5e1', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer' }}
            >
              编辑
            </button>
            <button
              type="button"
              onClick={onClose}
              style={{ border: 'none', background: 'none', fontSize: '20px', cursor: 'pointer', color: '#6b7280' }}
              aria-label="关闭弹窗"
            >
              ✕
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginBottom: '14px' }}>
          {item.tags.map((tag, idx) => (
            <span key={idx} className="jade-tag-chip">
              #{tag}
            </span>
          ))}
        </div>

        <div style={{ padding: '12px 14px', backgroundColor: '#f8fafc', borderLeft: '3px solid #2563eb', borderRadius: '6px', marginBottom: '16px' }}>
          <div style={{ fontSize: '12px', fontWeight: 600, color: '#1e40af', marginBottom: '4px' }}>内容介绍 / 推荐理由</div>
          <div style={{ fontSize: '14px', color: '#334155', lineHeight: '1.6' }}>{item.summary}</div>
        </div>

        {item.content && (
          <div style={{ padding: '16px 18px', backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '10px', marginBottom: '16px' }}>
            <MarkdownRenderer text={item.content} />
          </div>
        )}

        {item.display_mode === 'link_only' ? (
          <div style={{ padding: '14px 16px', backgroundColor: '#fffbeb', border: '1px solid #fde68a', borderRadius: '8px', marginBottom: '16px' }}>
            <p style={{ margin: '0 0 10px 0', fontSize: '13px', color: '#92400e', lineHeight: '1.6' }}>
              {item.content
                ? '以上为站内精读脉络；完整原文请前往原平台查看：'
                : '站内仅展示内容介绍，完整内容请前往原平台查看：'}
            </p>
            {item.source_url && (
              <a
                href={item.source_url}
                target="_blank"
                rel="noopener noreferrer"
                style={{ display: 'inline-block', padding: '8px 16px', backgroundColor: '#2563eb', color: '#fff', borderRadius: '8px', textDecoration: 'none', fontSize: '14px', fontWeight: 500 }}
              >
                前往原文阅读 / 观看 ↗
              </a>
            )}
          </div>
        ) : null}

        {item.display_mode === 'full_text' && item.source_url && (
          <div style={{ borderTop: '1px solid #e5e7eb', paddingTop: '12px', marginBottom: '16px', fontSize: '13px' }}>
            原文链接：
            <a href={item.source_url} target="_blank" rel="noopener noreferrer" style={{ color: '#2563eb' }}>
              {item.source_url} ↗
            </a>
          </div>
        )}

        {/* 个人收藏 / 已读打卡 / 实践笔记 */}
        <div style={{ backgroundColor: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: '10px', padding: '14px', marginBottom: '14px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '10px' }}>
            <span style={{ fontSize: '13px', fontWeight: 600, color: '#065f46' }}>
              个人收藏与实践笔记
              {item.bookmark_updated_at && (
                <span style={{ fontWeight: 400, fontSize: '11px', color: '#047857', marginLeft: '8px' }}>
                  最近更新：{item.bookmark_updated_at}
                </span>
              )}
            </span>
            <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
              <button
                type="button"
                disabled={bookmarkLoading || currentUserId === null}
                onClick={() => handleBookmarkStatusClick('to_read')}
                style={{
                  fontSize: '12px',
                  padding: '4px 10px',
                  borderRadius: '6px',
                  cursor: 'pointer',
                  border: item.bookmark_status === 'to_read' ? '1px solid #2563eb' : '1px solid #cbd5e1',
                  backgroundColor: item.bookmark_status === 'to_read' ? '#2563eb' : '#fff',
                  color: item.bookmark_status === 'to_read' ? '#fff' : '#334155',
                  fontWeight: item.bookmark_status === 'to_read' ? 600 : 400,
                }}
              >
                📌 想看
              </button>
              <button
                type="button"
                disabled={bookmarkLoading || currentUserId === null}
                onClick={() => handleBookmarkStatusClick('done')}
                style={{
                  fontSize: '12px',
                  padding: '4px 10px',
                  borderRadius: '6px',
                  cursor: 'pointer',
                  border: item.bookmark_status === 'done' ? '1px solid #059669' : '1px solid #cbd5e1',
                  backgroundColor: item.bookmark_status === 'done' ? '#059669' : '#fff',
                  color: item.bookmark_status === 'done' ? '#fff' : '#334155',
                  fontWeight: item.bookmark_status === 'done' ? 600 : 400,
                }}
              >
                ✅ 已读·已实践
              </button>
              {item.bookmark_status !== null && (
                <button
                  type="button"
                  disabled={bookmarkLoading || currentUserId === null}
                  onClick={handleBookmarkClearClick}
                  style={{ fontSize: '12px', padding: '4px 8px', borderRadius: '6px', border: '1px solid #e2e8f0', backgroundColor: '#fff', color: '#64748b', cursor: 'pointer' }}
                >
                  取消收藏
                </button>
              )}
            </div>
          </div>

          <form onSubmit={handleSaveNoteSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <textarea
              rows={3}
              value={noteInput}
              onChange={(e) => setNoteInput(e.target.value)}
              placeholder="记录你的核心启发、准备如何实践，或实践后的复盘反思..."
              style={{ padding: '8px 10px', borderRadius: '8px', border: '1px solid #bbf7d0', fontSize: '13px', resize: 'vertical', backgroundColor: '#fff' }}
            />
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
              <button
                type="submit"
                disabled={bookmarkLoading || currentUserId === null}
                style={{ fontSize: '12px', padding: '6px 12px', backgroundColor: '#059669', color: '#fff', border: 'none', borderRadius: '6px', cursor: 'pointer', fontWeight: 500 }}
              >
                {bookmarkLoading ? '保存中...' : '保存状态与笔记'}
              </button>
              {bookmarkSavedNotice && (
                <span style={{ fontSize: '12px', color: '#047857' }}>{bookmarkSavedNotice}</span>
              )}
            </div>
          </form>
        </div>

        <div className="jade-subcard" style={{ padding: '10px 14px' }}>
          <StarRatingControl
            item={item}
            disabled={ratingLoading || currentUserId === null}
            onRate={(score) => onRate(item.id, score)}
            onClear={() => onClearRating(item.id)}
          />
        </div>
      </div>
    </div>
  );
}
