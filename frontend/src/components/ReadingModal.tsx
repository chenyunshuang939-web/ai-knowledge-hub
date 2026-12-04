import React, { useEffect, useState } from 'react';
import { CONTENT_TYPE_LABELS, requestJson } from '../api';
import type { BookmarkStatus, CommentItem, ResourceItem } from '../types';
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
  onAdjustCommentCount: (resourceId: number, delta: number) => void;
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
  onAdjustCommentCount,
}: ReadingModalProps) {
  const [comments, setComments] = useState<CommentItem[]>([]);
  const [loadedCommentsResourceId, setLoadedCommentsResourceId] = useState<number | null>(null);
  const [commentInput, setCommentInput] = useState('');
  const [submittingComment, setSubmittingComment] = useState(false);
  const [deletingCommentId, setDeletingCommentId] = useState<number | null>(null);

  const [noteInput, setNoteInput] = useState(() => item.bookmark_note);
  const [copiedLink, setCopiedLink] = useState(false);
  const [bookmarkSavedNotice, setBookmarkSavedNotice] = useState('');

  const commentsLoading = loadedCommentsResourceId !== item.id;

  useEffect(() => {
    let cancelled = false;
    requestJson<CommentItem[]>(`/resources/${item.id}/comments`, undefined, '获取评论失败')
      .then((data) => {
        if (!cancelled) setComments(data);
      })
      .catch(() => {
        if (!cancelled) setComments([]);
      })
      .finally(() => {
        if (!cancelled) setLoadedCommentsResourceId(item.id);
      });
    return () => {
      cancelled = true;
    };
  }, [item.id]);

  const handleAddComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (currentUserId === null || !commentInput.trim()) return;
    setSubmittingComment(true);
    try {
      const created = await requestJson<CommentItem>(
        `/resources/${item.id}/comments`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ user_id: currentUserId, content: commentInput.trim() }),
        },
        '发表评论失败'
      );
      setComments((prev) => [created, ...prev]);
      setCommentInput('');
      onAdjustCommentCount(item.id, 1);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '发表评论失败');
    } finally {
      setSubmittingComment(false);
    }
  };

  const handleDeleteComment = async (commentId: number) => {
    if (currentUserId === null) return;
    setDeletingCommentId(commentId);
    try {
      await requestJson<{ message: string; id: number }>(
        `/comments/${commentId}?user_id=${currentUserId}`,
        { method: 'DELETE' },
        '删除评论失败'
      );
      setComments((prev) => prev.filter((c) => c.id !== commentId));
      onAdjustCommentCount(item.id, -1);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '删除评论失败');
    } finally {
      setDeletingCommentId(null);
    }
  };

  const handleCopyShareLink = async () => {
    const shareUrl = buildResourceShareUrl(item.id);
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2000);
    } catch {
      window.prompt('复制以下直达链接发给朋友：', shareUrl);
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
              {item.author && (
                <span style={{ fontSize: '12px', color: '#64748b' }}>作者/来源：{item.author}</span>
              )}
            </div>
            <h2 style={{ fontSize: '20px', fontWeight: 'bold', margin: 0 }}>{item.title}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            style={{ fontSize: '18px', background: 'none', border: 'none', cursor: 'pointer', color: '#6b7280' }}
          >
            ✕
          </button>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '12px', color: '#6b7280', marginBottom: '12px', gap: '8px', flexWrap: 'wrap' }}>
          <span>
            收录时间：{item.created_at}
            {item.curation_source !== 'manual' && ` · 来源：${item.curation_source === 'workflow' ? '工作流采集' : 'AI 草稿'}`}
          </span>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={handleCopyShareLink}
              style={{ fontSize: '12px', color: copiedLink ? '#047857' : '#475569', background: copiedLink ? '#ecfdf5' : '#f1f5f9', border: 'none', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer' }}
            >
              {copiedLink ? '✓ 已复制直达链接' : '复制直达链接'}
            </button>
            {item.review_status === 'pending_review' && (
              <button
                type="button"
                disabled={approving}
                onClick={() => onApprove(item.id)}
                style={{ fontSize: '12px', color: '#fff', background: '#059669', border: 'none', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer', fontWeight: 600 }}
              >
                {approving ? '发布中...' : '核验发布'}
              </button>
            )}
            <button
              type="button"
              onClick={() => onEdit(item)}
              style={{ fontSize: '12px', color: '#2563eb', background: '#eff6ff', border: 'none', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer' }}
            >
              编辑内容
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginBottom: '16px' }}>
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
                ? '以上为站内精读脉络；受限于版权或视频形式，完整原内容请前往原平台查看：'
                : '受限于版权或内容形式，站内仅展示内容介绍，请前往原平台完整阅读或观看：'}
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
        <div style={{ backgroundColor: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: '10px', padding: '14px', marginBottom: '16px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '10px' }}>
            <span style={{ fontSize: '13px', fontWeight: 600, color: '#065f46' }}>
              个人收藏与实践打卡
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
              rows={2}
              value={noteInput}
              onChange={(e) => setNoteInput(e.target.value)}
              placeholder="个人实践笔记（仅自己可见，如：本周准备如何用到工作中、实践后踩了什么坑...）"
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

        <div style={{ borderTop: '1px solid #e5e7eb', paddingTop: '14px', backgroundColor: '#f8fafc', padding: '12px 14px', borderRadius: '8px', marginBottom: '18px' }}>
          <StarRatingControl
            item={item}
            disabled={ratingLoading || currentUserId === null}
            onRate={(score) => onRate(item.id, score)}
            onClear={() => onClearRating(item.id)}
          />
        </div>

        <div style={{ borderTop: '1px solid #e5e7eb', paddingTop: '16px' }}>
          <h3 style={{ fontSize: '15px', fontWeight: 600, margin: '0 0 12px 0', color: '#111827' }}>
            读者评论与感悟（{item.comment_count}）
          </h3>
          <form onSubmit={handleAddComment} style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '14px' }}>
            <textarea
              rows={2}
              value={commentInput}
              onChange={(e) => setCommentInput(e.target.value)}
              placeholder="写下你的阅读感悟、实践反馈或补充思考..."
              required
              style={{ padding: '10px 12px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '13px', resize: 'vertical' }}
            />
            <button
              type="submit"
              disabled={submittingComment || currentUserId === null || !commentInput.trim()}
              style={{ alignSelf: 'flex-start', padding: '7px 14px', backgroundColor: '#2563eb', color: '#fff', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '13px', fontWeight: 500 }}
            >
              {submittingComment ? '发布中...' : '发表评论'}
            </button>
          </form>

          {commentsLoading ? (
            <div style={{ fontSize: '13px', color: '#64748b' }}>评论加载中...</div>
          ) : comments.length === 0 ? (
            <div style={{ fontSize: '13px', color: '#94a3b8' }}>还没有评论，写下你的第一条感悟吧。</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {comments.map((c) => (
                <div key={c.id} style={{ padding: '10px 12px', backgroundColor: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px', fontSize: '12px' }}>
                    <span style={{ fontWeight: 600, color: '#334155' }}>{c.author_name}</span>
                    <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                      <span style={{ color: '#94a3b8' }}>{c.created_at}</span>
                      {c.user_id === currentUserId && (
                        <button
                          type="button"
                          disabled={deletingCommentId === c.id}
                          onClick={() => handleDeleteComment(c.id)}
                          style={{ fontSize: '12px', color: '#dc2626', background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                        >
                          删除
                        </button>
                      )}
                    </div>
                  </div>
                  <div style={{ fontSize: '13px', color: '#374151', lineHeight: '1.6', whiteSpace: 'pre-wrap' }}>{c.content}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
