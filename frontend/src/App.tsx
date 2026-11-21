import React, { useEffect, useState } from 'react';
import type {
  CategoryItem,
  CommentItem,
  ContentType,
  DisplayMode,
  RatingSummary,
  RecommendResponse,
  ResourceItem,
  ReviewStatus,
  TagItem,
  UrlMetadataResponse,
  UserItem,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) || 'http://localhost:8000/api';
const STORAGE_USER_KEY = 'ai_hub_user_id';

const CONTENT_TYPE_LABELS: Record<ContentType, string> = {
  article: '文章',
  answer: '精选回答',
  video: '视频',
  idea: '想法',
};

export default function App() {
  const [users, setUsers] = useState<UserItem[]>([]);
  const [currentUserId, setCurrentUserId] = useState<number | null>(() => {
    const saved = localStorage.getItem(STORAGE_USER_KEY);
    const parsed = saved ? Number(saved) : NaN;
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
  });
  const [showNewUser, setShowNewUser] = useState(false);
  const [newUsername, setNewUsername] = useState('');
  const [switchingUser, setSwitchingUser] = useState(false);

  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [tags, setTags] = useState<TagItem[]>([]);
  const [resources, setResources] = useState<ResourceItem[]>([]);

  const [selectedCategoryId, setSelectedCategoryId] = useState<number | null>(null);
  const [selectedTag, setSelectedTag] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [appliedQuery, setAppliedQuery] = useState('');
  const [sortBy, setSortBy] = useState<'latest' | 'rating'>('latest');
  const [reviewStatusTab, setReviewStatusTab] = useState<ReviewStatus>('published');
  const [pendingCount, setPendingCount] = useState(0);
  const [approvingId, setApprovingId] = useState<number | null>(null);

  // 本地离线困境匹配
  const [dilemmaQuery, setDilemmaQuery] = useState('');
  const [dilemmaLoading, setDilemmaLoading] = useState(false);
  const [dilemmaError, setDilemmaError] = useState('');
  const [dilemmaResult, setDilemmaResult] = useState<RecommendResponse | null>(null);

  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState('');

  // 新建大类
  const [showNewCategory, setShowNewCategory] = useState(false);
  const [newCategoryName, setNewCategoryName] = useState('');
  const [creatingCategory, setCreatingCategory] = useState(false);

  // 管理当前选中标签的跨大类归属与标签定义
  const [editingTagId, setEditingTagId] = useState<number | null>(null);
  const [editingCategoryIds, setEditingCategoryIds] = useState<number[]>([]);
  const [savingTagCategories, setSavingTagCategories] = useState(false);
  const [editingTagDescId, setEditingTagDescId] = useState<number | null>(null);
  const [tagDescInput, setTagDescInput] = useState('');
  const [savingTagDesc, setSavingTagDesc] = useState(false);

  // 新建小类标签 & 过滤空标签
  const [showNewTag, setShowNewTag] = useState(false);
  const [newTagName, setNewTagName] = useState('');
  const [newTagDesc, setNewTagDesc] = useState('');
  const [newTagCategoryIds, setNewTagCategoryIds] = useState<number[]>([]);
  const [creatingTag, setCreatingTag] = useState(false);
  const [hideEmptyTags, setHideEmptyTags] = useState(false);

  // 收录/编辑表单
  const [formOpen, setFormOpen] = useState(false);
  const [editingResourceId, setEditingResourceId] = useState<number | null>(null);
  const [title, setTitle] = useState('');
  const [summary, setSummary] = useState('');
  const [author, setAuthor] = useState('');
  const [sourceUrl, setSourceUrl] = useState('');
  const [contentType, setContentType] = useState<ContentType>('article');
  const [displayMode, setDisplayMode] = useState<DisplayMode>('full_text');
  const [tagsInput, setTagsInput] = useState('');
  const [content, setContent] = useState('');
  const [verifyUrlOnSave, setVerifyUrlOnSave] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [fetchingMeta, setFetchingMeta] = useState(false);
  const [metaNotice, setMetaNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [selectedItem, setSelectedItem] = useState<ResourceItem | null>(null);
  const [ratingLoadingId, setRatingLoadingId] = useState<number | null>(null);
  const [comments, setComments] = useState<CommentItem[]>([]);
  const [commentsLoading, setCommentsLoading] = useState(false);
  const [commentInput, setCommentInput] = useState('');
  const [submittingComment, setSubmittingComment] = useState(false);
  const [deletingCommentId, setDeletingCommentId] = useState<number | null>(null);

  const fetchUsers = async (): Promise<number | null> => {
    const res = await fetch(`${API_BASE}/users`);
    if (!res.ok) throw new Error(`获取用户失败（HTTP ${res.status}）`);
    const data: UserItem[] = await res.json();
    setUsers(data);
    if (data.length === 0) return null;
    const valid = currentUserId !== null && data.some((u) => u.id === currentUserId);
    const activeId = valid ? currentUserId : data[0].id;
    if (activeId !== currentUserId) {
      setCurrentUserId(activeId);
      localStorage.setItem(STORAGE_USER_KEY, String(activeId));
    }
    return activeId;
  };

  const fetchNavigation = async (categoryId: number | null) => {
    const [catRes, tagRes] = await Promise.all([
      fetch(`${API_BASE}/categories`),
      fetch(`${API_BASE}/tags${categoryId !== null ? `?category_id=${categoryId}` : ''}`),
    ]);
    if (!catRes.ok) throw new Error(`获取大类失败（HTTP ${catRes.status}）`);
    if (!tagRes.ok) throw new Error(`获取标签失败（HTTP ${tagRes.status}）`);
    const [catData, tagData]: [CategoryItem[], TagItem[]] = await Promise.all([
      catRes.json(),
      tagRes.json(),
    ]);
    setCategories(catData);
    setTags(tagData);
  };

  const fetchPendingCount = async () => {
    const res = await fetch(`${API_BASE}/resources/pending-count`);
    if (!res.ok) return;
    const data: { pending_count: number } = await res.json();
    setPendingCount(data.pending_count ?? 0);
  };

  const fetchResources = async (
    categoryId: number | null,
    tag: string | null,
    query: string,
    userId: number | null,
    sort: 'latest' | 'rating',
    status: ReviewStatus
  ) => {
    const params = new URLSearchParams();
    if (categoryId !== null) params.set('category_id', String(categoryId));
    if (tag) params.set('tag', tag);
    if (query.trim()) params.set('q', query.trim());
    if (userId !== null) params.set('user_id', String(userId));
    if (sort === 'rating') params.set('sort', 'rating');
    params.set('status', status);
    const qs = params.toString();
    const res = await fetch(`${API_BASE}/resources${qs ? `?${qs}` : ''}`);
    if (!res.ok) throw new Error(`获取列表失败（HTTP ${res.status}）`);
    const data: ResourceItem[] = await res.json();
    setResources(data);
    setSelectedItem((prev) => (prev ? data.find((d) => d.id === prev.id) ?? null : null));
  };

  const loadAll = async (
    categoryId = selectedCategoryId,
    tag = selectedTag,
    query = appliedQuery,
    userId = currentUserId,
    sort = sortBy,
    status = reviewStatusTab
  ) => {
    setLoading(true);
    setLoadError('');
    try {
      const resolvedUserId = userId ?? (await fetchUsers());
      if (users.length === 0 && userId !== null) {
        await fetchUsers();
      }
      await Promise.all([
        fetchNavigation(categoryId),
        fetchResources(categoryId, tag, query, resolvedUserId, sort, status),
        fetchPendingCount(),
      ]);
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : '获取数据失败，请检查后端连接');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll(selectedCategoryId, selectedTag, appliedQuery, currentUserId, sortBy, reviewStatusTab);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCategoryId, selectedTag, appliedQuery, currentUserId, sortBy, reviewStatusTab]);

  const selectedCategory = categories.find((c) => c.id === selectedCategoryId) ?? null;
  const activeTagObj = selectedTag ? tags.find((t) => t.name === selectedTag) ?? null : null;

  const handleSelectCategory = (categoryId: number | null) => {
    setSelectedCategoryId(categoryId);
    setSelectedTag(null);
    setEditingTagId(null);
    setEditingTagDescId(null);
  };

  const handleSelectTag = (tagName: string | null) => {
    setSelectedTag(tagName);
    setEditingTagId(null);
    setEditingTagDescId(null);
  };

  const handleCardTagClick = (tagName: string) => {
    // 若当前在大类视图下且该标签不在当前大类列表里，切回“全部大类”以确保能看到该标签的全部内容
    if (selectedCategoryId !== null && !tags.some((t) => t.name === tagName)) {
      setSelectedCategoryId(null);
    }
    setSelectedTag(tagName);
    setEditingTagId(null);
    setEditingTagDescId(null);
  };

  const handleCreateCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCategoryName.trim()) return;
    setCreatingCategory(true);
    try {
      const res = await fetch(`${API_BASE}/categories`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: newCategoryName.trim() }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '创建大类失败');
      }
      setNewCategoryName('');
      setShowNewCategory(false);
      await fetchNavigation(selectedCategoryId);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '创建大类失败');
    } finally {
      setCreatingCategory(false);
    }
  };

  const toggleIdInList = (list: number[], id: number) =>
    list.includes(id) ? list.filter((item) => item !== id) : [...list, id];

  const openTagCategoryEditor = (tagObj: TagItem) => {
    setEditingTagId(tagObj.id);
    setEditingCategoryIds(tagObj.category_ids);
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

  const handleCreateTag = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTagName.trim()) return;
    setCreatingTag(true);
    try {
      const res = await fetch(`${API_BASE}/tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: newTagName.trim(),
          description: newTagDesc.trim(),
          category_ids: newTagCategoryIds,
        }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '创建标签失败');
      }
      setNewTagName('');
      setNewTagDesc('');
      setNewTagCategoryIds([]);
      setShowNewTag(false);
      await loadAll(selectedCategoryId, selectedTag, appliedQuery);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '创建标签失败');
    } finally {
      setCreatingTag(false);
    }
  };

  const handleSaveTagCategories = async () => {
    if (editingTagId === null) return;
    setSavingTagCategories(true);
    try {
      const res = await fetch(`${API_BASE}/tags/${editingTagId}/categories`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ category_ids: editingCategoryIds }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '保存标签归属失败');
      }
      setEditingTagId(null);
      await loadAll(selectedCategoryId, selectedTag, appliedQuery);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '保存标签归属失败');
    } finally {
      setSavingTagCategories(false);
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setAppliedQuery(searchQuery.trim());
  };

  const resetResourceForm = () => {
    setEditingResourceId(null);
    setTitle('');
    setSummary('');
    setAuthor('');
    setSourceUrl('');
    setContentType('article');
    setDisplayMode('full_text');
    setTagsInput('');
    setContent('');
    setVerifyUrlOnSave(true);
    setMetaNotice(null);
  };

  const handleFetchUrlMetadata = async () => {
    const targetUrl = sourceUrl.trim();
    if (!targetUrl) {
      setMetaNotice({ type: 'err', text: '请先输入或粘贴原文链接' });
      return;
    }
    setFetchingMeta(true);
    setMetaNotice(null);
    try {
      const res = await fetch(`${API_BASE}/metadata/fetch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: targetUrl }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '读取网页信息失败');
      }
      const data: UrlMetadataResponse = await res.json();
      setSourceUrl(data.url || targetUrl);
      if (data.title) setTitle(data.title);
      if (data.author) setAuthor(data.author);
      if (data.summary) setSummary(data.summary);
      if (data.suggested_content_type) setContentType(data.suggested_content_type);
      if (data.content_valid && data.content) {
        setContent(data.content);
        if (editingResourceId === null) {
          setDisplayMode('full_text');
        }
      }
      setMetaNotice({
        type: data.content_valid ? 'ok' : 'err',
        text: data.content_warning || (data.title || data.summary
          ? '已读取网页标题与简介，你可以继续修改或补充标签'
          : '已连接网页但未提取到标题/简介，请手动补充'),
      });
    } catch (err: unknown) {
      setMetaNotice({
        type: 'err',
        text: err instanceof Error ? err.message : '读取网页信息失败，请手动填写',
      });
    } finally {
      setFetchingMeta(false);
    }
  };

  const startEditResource = (item: ResourceItem) => {
    setEditingResourceId(item.id);
    setTitle(item.title);
    setSummary(item.summary);
    setAuthor(item.author);
    setSourceUrl(item.source_url);
    setContentType(item.content_type);
    setDisplayMode(item.display_mode);
    setTagsInput(item.tags.join(', '));
    setContent(item.content);
    setSelectedItem(null);
    setFormOpen(true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleSaveTagDescription = async (e: React.FormEvent) => {
    e.preventDefault();
    if (editingTagDescId === null) return;
    setSavingTagDesc(true);
    try {
      const res = await fetch(`${API_BASE}/tags/${editingTagDescId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ description: tagDescInput }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '保存标签说明失败');
      }
      setEditingTagDescId(null);
      await fetchNavigation(selectedCategoryId);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '保存标签说明失败');
    } finally {
      setSavingTagDesc(false);
    }
  };

  const handleAddResource = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    if (displayMode === 'full_text' && !content.trim()) return;
    if (displayMode === 'link_only' && !sourceUrl.trim()) return;
    setSubmitting(true);

    const tagsArray = tagsInput
      .split(/[,，]/)
      .map((t) => t.trim())
      .filter((t) => t.length > 0);

    try {
      const isEditing = editingResourceId !== null;
      const url = isEditing
        ? `${API_BASE}/resources/${editingResourceId}${currentUserId !== null ? `?user_id=${currentUserId}` : ''}`
        : `${API_BASE}/resources`;
      const res = await fetch(url, {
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
          category_id: selectedCategoryId,
          verify_url: Boolean(sourceUrl.trim()) && verifyUrlOnSave,
        }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '保存失败');
      }
      resetResourceForm();
      if (isEditing) {
        setFormOpen(false);
        await loadAll(selectedCategoryId, selectedTag, appliedQuery);
      } else {
        setSearchQuery('');
        setAppliedQuery('');
        setSelectedTag(null);
        await loadAll(selectedCategoryId, null, '');
      }
    } catch (err: unknown) {
      alert(`保存失败: ${err instanceof Error ? err.message : '请检查后端连接'}`);
    } finally {
      setSubmitting(false);
    }
  };

  const handleSwitchUser = (userId: number) => {
    setCurrentUserId(userId);
    localStorage.setItem(STORAGE_USER_KEY, String(userId));
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newUsername.trim()) return;
    setSwitchingUser(true);
    try {
      const res = await fetch(`${API_BASE}/users`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: newUsername.trim() }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '切换用户失败');
      }
      const user: UserItem = await res.json();
      setNewUsername('');
      setShowNewUser(false);
      await fetchUsers();
      handleSwitchUser(user.id);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '切换用户失败');
    } finally {
      setSwitchingUser(false);
    }
  };

  const applyRatingUpdate = (summaryData: RatingSummary) => {
    const patch = (item: ResourceItem): ResourceItem =>
      item.id === summaryData.resource_id
        ? {
            ...item,
            rating_count: summaryData.rating_count,
            avg_score: summaryData.avg_score,
            my_score: summaryData.my_score,
          }
        : item;
    setResources((prev) => prev.map(patch));
    setSelectedItem((prev) => (prev ? patch(prev) : null));
  };

  const handleRateResource = async (resourceId: number, score: number) => {
    if (currentUserId === null) return;
    setRatingLoadingId(resourceId);
    try {
      const res = await fetch(`${API_BASE}/resources/${resourceId}/rating`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: currentUserId, score }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '评分失败');
      }
      const data: RatingSummary = await res.json();
      applyRatingUpdate(data);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '评分失败');
    } finally {
      setRatingLoadingId(null);
    }
  };

  const handleClearRating = async (resourceId: number) => {
    if (currentUserId === null) return;
    setRatingLoadingId(resourceId);
    try {
      const res = await fetch(`${API_BASE}/resources/${resourceId}/rating?user_id=${currentUserId}`, {
        method: 'DELETE',
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '取消评分失败');
      }
      const data: RatingSummary = await res.json();
      applyRatingUpdate(data);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '取消评分失败');
    } finally {
      setRatingLoadingId(null);
    }
  };

  useEffect(() => {
    const resourceId = selectedItem?.id;
    if (!resourceId) {
      setComments([]);
      setCommentInput('');
      return;
    }
    let cancelled = false;
    setCommentsLoading(true);
    fetch(`${API_BASE}/resources/${resourceId}/comments`)
      .then(async (res) => {
        if (!res.ok) throw new Error(`获取评论失败（HTTP ${res.status}）`);
        return (await res.json()) as CommentItem[];
      })
      .then((data) => {
        if (!cancelled) setComments(data);
      })
      .catch(() => {
        if (!cancelled) setComments([]);
      })
      .finally(() => {
        if (!cancelled) setCommentsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedItem?.id]);

  const adjustCommentCount = (resourceId: number, delta: number) => {
    const patch = (item: ResourceItem): ResourceItem =>
      item.id === resourceId
        ? { ...item, comment_count: Math.max(0, item.comment_count + delta) }
        : item;
    setResources((prev) => prev.map(patch));
    setSelectedItem((prev) => (prev ? patch(prev) : null));
  };

  const handleAddComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedItem || currentUserId === null || !commentInput.trim()) return;
    setSubmittingComment(true);
    try {
      const res = await fetch(`${API_BASE}/resources/${selectedItem.id}/comments`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: currentUserId, content: commentInput.trim() }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '发表评论失败');
      }
      const created: CommentItem = await res.json();
      setComments((prev) => [created, ...prev]);
      setCommentInput('');
      adjustCommentCount(selectedItem.id, 1);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '发表评论失败');
    } finally {
      setSubmittingComment(false);
    }
  };

  const handleDeleteComment = async (commentId: number) => {
    if (!selectedItem || currentUserId === null) return;
    setDeletingCommentId(commentId);
    try {
      const res = await fetch(`${API_BASE}/comments/${commentId}?user_id=${currentUserId}`, {
        method: 'DELETE',
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '删除评论失败');
      }
      setComments((prev) => prev.filter((c) => c.id !== commentId));
      adjustCommentCount(selectedItem.id, -1);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '删除评论失败');
    } finally {
      setDeletingCommentId(null);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('确定要删除这篇文章吗？')) return;
    try {
      const res = await fetch(`${API_BASE}/resources/${id}`, {
        method: 'DELETE',
      });
      if (!res.ok) throw new Error(`删除失败（HTTP ${res.status}）`);
      if (selectedItem?.id === id) setSelectedItem(null);
      await loadAll(selectedCategoryId, selectedTag, appliedQuery);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '删除失败，请检查后端连接');
    }
  };

  const handleApproveResource = async (id: number) => {
    setApprovingId(id);
    try {
      const url = `${API_BASE}/resources/${id}/approve${currentUserId !== null ? `?user_id=${currentUserId}` : ''}`;
      const res = await fetch(url, { method: 'POST' });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || '核验发布失败');
      }
      if (selectedItem?.id === id) setSelectedItem(null);
      await loadAll(selectedCategoryId, selectedTag, appliedQuery, currentUserId, sortBy, reviewStatusTab);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '核验发布失败');
    } finally {
      setApprovingId(null);
    }
  };

  const handleDilemmaMatch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = dilemmaQuery.trim();
    if (!q) {
      setDilemmaResult(null);
      setDilemmaError('');
      return;
    }
    setDilemmaLoading(true);
    setDilemmaError('');
    try {
      const params = new URLSearchParams({ q, limit: '5' });
      if (currentUserId !== null) params.set('user_id', String(currentUserId));
      const res = await fetch(`${API_BASE}/recommend?${params.toString()}`);
      if (!res.ok) throw new Error(`匹配失败（HTTP ${res.status}）`);
      const data: RecommendResponse = await res.json();
      setDilemmaResult(data);
    } catch (err: unknown) {
      setDilemmaError(err instanceof Error ? err.message : '匹配失败，请检查后端连接');
    } finally {
      setDilemmaLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: '960px', margin: '0 auto', padding: '24px', fontFamily: 'system-ui, sans-serif', color: '#1f2937' }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px', marginBottom: '24px', borderBottom: '1px solid #e5e7eb', paddingBottom: '12px' }}>
        <h1 style={{ fontSize: '24px', fontWeight: 'bold', margin: 0 }}>
          知识精选 · 从一个具体问题开始
        </h1>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={() => setReviewStatusTab((prev) => (prev === 'published' ? 'pending_review' : 'published'))}
            style={{
              fontSize: '12px',
              padding: '5px 10px',
              borderRadius: '6px',
              cursor: 'pointer',
              border: reviewStatusTab === 'pending_review' ? '1px solid #d97706' : '1px solid #cbd5e1',
              backgroundColor: reviewStatusTab === 'pending_review' ? '#fef3c7' : pendingCount > 0 ? '#fffbeb' : '#fff',
              color: reviewStatusTab === 'pending_review' || pendingCount > 0 ? '#92400e' : '#334155',
              fontWeight: pendingCount > 0 || reviewStatusTab === 'pending_review' ? 600 : 400,
            }}
          >
            {reviewStatusTab === 'pending_review' ? '← 返回已发布精选' : `待核验队列（${pendingCount}）`}
          </button>
          <label style={{ fontSize: '13px', color: '#475569' }}>
            当前读者：
            <select
              aria-label="当前读者"
              value={currentUserId ?? ''}
              onChange={(e) => handleSwitchUser(Number(e.target.value))}
              style={{ marginLeft: '6px', padding: '5px 8px', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '13px', backgroundColor: '#fff' }}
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
            onClick={() => setShowNewUser((prev) => !prev)}
            style={{ fontSize: '12px', color: '#2563eb', background: 'none', border: '1px solid #bfdbfe', borderRadius: '6px', padding: '5px 10px', cursor: 'pointer' }}
          >
            {showNewUser ? '取消' : '+ 新建/切换读者'}
          </button>
        </div>
      </header>

      {showNewUser && (
        <form onSubmit={handleCreateUser} style={{ display: 'flex', gap: '8px', justifyContent: 'flex-end', marginBottom: '16px' }}>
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
            style={{ padding: '6px 12px', backgroundColor: '#2563eb', color: '#fff', border: 'none', borderRadius: '6px', cursor: 'pointer', fontSize: '13px' }}
          >
            {switchingUser ? '切换中...' : '确认切换'}
          </button>
        </form>
      )}

      {/* 第一层：大类导航 */}
      <section aria-labelledby="categories-heading" style={{ marginBottom: '20px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
          <h2 id="categories-heading" style={{ fontSize: '18px', margin: 0 }}>1. 选择大类</h2>
          <button
            type="button"
            onClick={() => setShowNewCategory((prev) => !prev)}
            style={{ fontSize: '13px', color: '#2563eb', background: 'none', border: '1px solid #bfdbfe', borderRadius: '8px', padding: '4px 10px', cursor: 'pointer' }}
          >
            {showNewCategory ? '取消' : '+ 新建大类'}
          </button>
        </div>

        {showNewCategory && (
          <form onSubmit={handleCreateCategory} style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
            <input
              type="text"
              value={newCategoryName}
              onChange={(e) => setNewCategoryName(e.target.value)}
              placeholder="输入新大类名称，如：哲学、投资"
              style={{ flex: 1, maxWidth: '280px', padding: '8px 12px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
            />
            <button
              type="submit"
              disabled={creatingCategory}
              style={{ padding: '8px 14px', backgroundColor: '#2563eb', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer', fontSize: '13px' }}
            >
              {creatingCategory ? '创建中...' : '确认创建'}
            </button>
          </form>
        )}

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          <button
            type="button"
            aria-pressed={selectedCategoryId === null}
            onClick={() => handleSelectCategory(null)}
            style={categoryButtonStyle(selectedCategoryId === null)}
          >
            全部大类
          </button>
          {categories.map((cat) => (
            <button
              key={cat.id}
              type="button"
              aria-pressed={selectedCategoryId === cat.id}
              onClick={() => handleSelectCategory(cat.id)}
              title={cat.description || cat.name}
              style={categoryButtonStyle(selectedCategoryId === cat.id)}
            >
              {cat.name} · {cat.resource_count}
            </button>
          ))}
        </div>
      </section>

      {/* 第二层：细分标签导航 */}
      <section aria-labelledby="tags-heading" style={{ marginBottom: '24px', padding: '16px', backgroundColor: '#f8fafc', borderRadius: '12px', border: '1px solid #e2e8f0' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', flexWrap: 'wrap', gap: '8px' }}>
          <div>
            <h2 id="tags-heading" style={{ fontSize: '16px', margin: 0 }}>
              2. {selectedCategory ? `「${selectedCategory.name}」下的具体标签` : '全部具体标签'}
            </h2>
            <div style={{ fontSize: '12px', color: '#64748b', marginTop: '2px' }}>
              同一个具体标签（如“阳明哲学”“注意力管理”）可同时属于多个大类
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
          <form onSubmit={handleCreateTag} style={{ marginBottom: '12px', padding: '12px', backgroundColor: '#fff', borderRadius: '8px', border: '1px solid #cbd5e1', display: 'flex', flexDirection: 'column', gap: '8px' }}>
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

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          <button
            type="button"
            aria-pressed={selectedTag === null}
            onClick={() => handleSelectTag(null)}
            style={tagButtonStyle(selectedTag === null)}
          >
            全部标签
          </button>
          {tags
            .filter((tagItem) => !hideEmptyTags || tagItem.resource_count > 0 || selectedTag === tagItem.name)
            .map((tagItem) => (
            <button
              key={tagItem.id}
              type="button"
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

        {!loading && !loadError && tags.length === 0 && (
          <p style={{ color: '#64748b', fontSize: '13px', marginTop: '12px', marginBottom: 0 }}>
            {selectedCategory
              ? `「${selectedCategory.name}」下还没有标签。你可以切换到“全部大类”为已有标签分配归属，或在当前大类下直接收录新内容。`
              : '还没有标签。收录内容时，可以先添加“数学”“注意力管理”“拖延”等具体标签。'}
          </p>
        )}

        {/* 选中具体标签后，展示其定义、所属大类并支持多对多分配 */}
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
              <form onSubmit={handleSaveTagDescription} style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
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
                      style={{ display: 'inline-block', marginLeft: '6px', padding: '2px 8px', backgroundColor: '#e0e7ff', color: '#1e40af', borderRadius: '6px', fontSize: '12px' }}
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
                  onClick={() => openTagCategoryEditor(activeTagObj)}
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
                    onClick={handleSaveTagCategories}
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

      {loadError && (
        <div role="alert" style={{ padding: '16px', background: '#fff1f2', marginBottom: '20px', borderRadius: '8px' }}>
          内容加载失败：{loadError}。请确认后端和数据库已启动。
          <button type="button" onClick={() => loadAll()} style={{ marginLeft: '12px' }}>重新加载</button>
        </div>
      )}

      {/* 本地离线困境匹配（同义扩展 + 跨标签打分，无需外部大模型） */}
      <section style={{ backgroundColor: '#eff6ff', padding: '16px 20px', borderRadius: '12px', border: '1px solid #bfdbfe', marginBottom: '20px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '10px' }}>
          <div>
            <h2 style={{ fontSize: '16px', margin: '0 0 2px 0', color: '#1e3a8a' }}>困境智能匹配（本地离线）</h2>
            <p style={{ fontSize: '12px', margin: 0, color: '#475569' }}>
              输入真实问题或困境，基于站内词典扩展、标签与正文权重、人工评分直接匹配已核验内容。
            </p>
          </div>
        </div>
        <form onSubmit={handleDilemmaMatch} style={{ display: 'flex', gap: '10px' }}>
          <input
            type="text"
            value={dilemmaQuery}
            onChange={(e) => setDilemmaQuery(e.target.value)}
            aria-label="输入你的具体困境"
            placeholder="例如：白天老是被会议打断写不了代码、看了很多书却记不住、和伴侣一沟通就吵架..."
            style={{ flex: 1, padding: '10px 14px', borderRadius: '8px', border: '1px solid #93c5fd', fontSize: '14px', backgroundColor: '#fff' }}
          />
          <button
            type="submit"
            disabled={dilemmaLoading}
            style={{ padding: '10px 18px', backgroundColor: '#1d4ed8', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: '500' }}
          >
            {dilemmaLoading ? '匹配中...' : '智能匹配'}
          </button>
          {(dilemmaQuery || dilemmaResult) && (
            <button
              type="button"
              onClick={() => {
                setDilemmaQuery('');
                setDilemmaResult(null);
                setDilemmaError('');
              }}
              style={{ padding: '10px 14px', backgroundColor: '#e2e8f0', color: '#334155', border: 'none', borderRadius: '8px', cursor: 'pointer' }}
            >
              清空
            </button>
          )}
        </form>

        {dilemmaError && (
          <div style={{ marginTop: '10px', fontSize: '13px', color: '#b91c1c' }}>{dilemmaError}</div>
        )}

        {dilemmaResult && (
          <div style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid #bfdbfe' }}>
            {dilemmaResult.recommended_tags.length > 0 && (
              <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '6px', marginBottom: '12px' }}>
                <span style={{ fontSize: '12px', color: '#1e40af', fontWeight: 600 }}>推荐切入标签：</span>
                {dilemmaResult.recommended_tags.map((tag) => (
                  <button
                    key={tag}
                    type="button"
                    onClick={() => handleCardTagClick(tag)}
                    style={{ fontSize: '12px', padding: '3px 10px', borderRadius: '999px', border: '1px solid #93c5fd', backgroundColor: '#fff', color: '#1d4ed8', cursor: 'pointer' }}
                  >
                    #{tag}
                  </button>
                ))}
              </div>
            )}

            {dilemmaResult.items.length === 0 ? (
              <div style={{ fontSize: '13px', color: '#64748b' }}>暂未匹配到高相关已核验内容，建议尝试点击上方分类或补充更具体的关键词。</div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {dilemmaResult.items.map((entry, idx) => (
                  <div
                    key={entry.resource.id}
                    style={{ backgroundColor: '#fff', border: '1px solid #dbeafe', borderRadius: '8px', padding: '10px 12px', display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px' }}
                  >
                    <div style={{ flex: 1 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '4px' }}>
                        <span style={{ fontSize: '11px', fontWeight: 700, color: '#1d4ed8' }}>#{idx + 1}</span>
                        <button
                          type="button"
                          onClick={() => setSelectedItem(entry.resource)}
                          style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontSize: '14px', fontWeight: 600, color: '#111827', textAlign: 'left' }}
                        >
                          {entry.resource.title}
                        </button>
                        <span style={{ fontSize: '11px', padding: '1px 6px', borderRadius: '6px', backgroundColor: '#eff6ff', color: '#1d4ed8' }}>
                          匹配分 {entry.score}
                        </span>
                        {entry.resource.avg_score !== null && (
                          <span style={{ fontSize: '11px', color: '#b45309' }}>★ {entry.resource.avg_score}</span>
                        )}
                      </div>
                      <div style={{ fontSize: '12px', color: '#475569', marginBottom: '4px' }}>{entry.resource.summary}</div>
                      {entry.match_reasons.length > 0 && (
                        <div style={{ fontSize: '11px', color: '#047857' }}>
                          命中依据：{entry.match_reasons.join(' · ')}
                        </div>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedItem(entry.resource)}
                      style={{ fontSize: '12px', color: '#2563eb', background: '#eff6ff', border: 'none', borderRadius: '6px', padding: '6px 10px', cursor: 'pointer', whiteSpace: 'nowrap' }}
                    >
                      立即阅读
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      {/* 次要入口：关键词搜索 */}
      <section style={{ backgroundColor: '#f8fafc', padding: '16px 20px', borderRadius: '12px', border: '1px solid #e2e8f0', marginBottom: '28px' }}>
        <form onSubmit={handleSearch} style={{ display: 'flex', gap: '10px' }}>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="在当前条件下搜索"
            placeholder="在当前大类/标签下搜索标题、摘要或正文..."
            style={{ flex: 1, padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
          />
          <button
            type="submit"
            style={{ padding: '10px 20px', backgroundColor: '#2563eb', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: '500' }}
          >
            搜索
          </button>
          {(searchQuery || appliedQuery) && (
            <button
              type="button"
              onClick={() => {
                setSearchQuery('');
                setAppliedQuery('');
              }}
              style={{ padding: '10px 16px', backgroundColor: '#e2e8f0', color: '#334155', border: 'none', borderRadius: '8px', cursor: 'pointer' }}
            >
              重置
            </button>
          )}
        </form>
      </section>

      {/* 收录/编辑表单（默认折叠） */}
      <section style={{ marginBottom: '32px', backgroundColor: '#fff', padding: '20px', borderRadius: '12px', border: '1px solid #e5e7eb' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px' }}>
          <button
            type="button"
            aria-expanded={formOpen}
            onClick={() => {
              if (formOpen && editingResourceId !== null) {
                resetResourceForm();
              }
              setFormOpen((prev) => !prev);
            }}
            style={{ fontSize: '16px', fontWeight: '600', cursor: 'pointer', background: 'none', border: 'none', padding: 0, color: '#111827', textAlign: 'left' }}
          >
            {formOpen ? '▾ ' : '▸ '}
            {editingResourceId !== null ? `正在编辑：${title || '未命名内容'}` : '收录一篇值得阅读的内容'}
          </button>
          {editingResourceId !== null && (
            <button
              type="button"
              onClick={() => {
                resetResourceForm();
                setFormOpen(false);
              }}
              style={{ fontSize: '12px', color: '#64748b', background: '#f1f5f9', border: 'none', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer' }}
            >
              取消编辑
            </button>
          )}
        </div>

        {formOpen && (
          <form onSubmit={handleAddResource} style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginTop: '14px' }}>
            <div style={{ fontSize: '12px', color: '#475569', backgroundColor: '#f8fafc', padding: '8px 12px', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
              精选标准：回答具体问题 · 论据或推理清楚 · 提供新理解或可用方法 · 注明适用边界
            </div>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' }}>
              <input
                type="url"
                value={sourceUrl}
                onChange={(e) => setSourceUrl(e.target.value)}
                placeholder={displayMode === 'link_only' ? '原文链接（必填，粘贴后可点击右侧自动读取信息）' : '原文链接（选填，粘贴后可点击右侧自动读取信息）'}
                required={displayMode === 'link_only'}
                style={{ flex: 1, minWidth: '240px', padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
              />
              <button
                type="button"
                disabled={fetchingMeta}
                onClick={handleFetchUrlMetadata}
                style={{ padding: '10px 14px', backgroundColor: '#eff6ff', color: '#1d4ed8', border: '1px solid #bfdbfe', borderRadius: '8px', cursor: fetchingMeta ? 'not-allowed' : 'pointer', fontSize: '13px', fontWeight: 500 }}
              >
                {fetchingMeta ? '读取中...' : '自动读取信息'}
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
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="内容标题（必填）"
                required
                style={{ flex: 2, minWidth: '220px', padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
              />
              <select
                aria-label="内容形式"
                value={contentType}
                onChange={(e) => setContentType(e.target.value as ContentType)}
                style={{ padding: '10px 12px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px', backgroundColor: '#fff' }}
              >
                <option value="article">文章</option>
                <option value="answer">精选回答</option>
                <option value="video">视频</option>
                <option value="idea">想法</option>
              </select>
              <select
                aria-label="展示方式"
                value={displayMode}
                onChange={(e) => setDisplayMode(e.target.value as DisplayMode)}
                style={{ padding: '10px 12px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px', backgroundColor: '#fff' }}
              >
                <option value="full_text">站内完整展示</option>
                <option value="link_only">版权受限 · 仅展示外链</option>
              </select>
            </div>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
              <input
                type="text"
                value={author}
                onChange={(e) => setAuthor(e.target.value)}
                placeholder="作者 / 来源（选填，如：阮一峰、知乎）"
                style={{ flex: 1, minWidth: '180px', padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
              />
              <input
                type="text"
                value={tagsInput}
                onChange={(e) => setTagsInput(e.target.value)}
                placeholder="具体标签（逗号分隔，如：注意力管理, 数学）"
                style={{ flex: 2, minWidth: '220px', padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px' }}
              />
            </div>
            <textarea
              rows={2}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="内容介绍 / 推荐理由（建议说明：讨论什么问题、适合谁、为什么值得看；留空则自动截取正文）"
              style={{ padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px', resize: 'vertical' }}
            />
            {selectedCategory && (
              <div style={{ fontSize: '12px', color: '#64748b' }}>
                提示：当前处于「{selectedCategory.name}」大类下，新创建的标签将自动归入该大类（之后可随时调整为多大类归属）。
              </div>
            )}
            <textarea
              rows={4}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder={
                displayMode === 'full_text'
                  ? '粘贴或输入完整正文内容（必填）...'
                  : '选填：可留空，或填写少量精彩节选/个人笔记...'
              }
              required={displayMode === 'full_text'}
              style={{ padding: '10px 14px', borderRadius: '8px', border: '1px solid #cbd5e1', fontSize: '14px', resize: 'vertical' }}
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
                disabled={submitting}
                style={{ padding: '10px 22px', backgroundColor: '#059669', color: '#fff', border: 'none', borderRadius: '8px', cursor: 'pointer', fontWeight: '500' }}
              >
                {submitting ? '保存中...' : editingResourceId !== null ? '保存修改' : '保存到数据库'}
              </button>
              {editingResourceId !== null && (
                <button
                  type="button"
                  onClick={() => {
                    resetResourceForm();
                    setFormOpen(false);
                  }}
                  style={{ padding: '10px 16px', backgroundColor: '#e2e8f0', color: '#334155', border: 'none', borderRadius: '8px', cursor: 'pointer' }}
                >
                  取消编辑
                </button>
              )}
            </div>
          </form>
        )}
      </section>

      {/* 内容列表 */}
      <section>
        {reviewStatusTab === 'pending_review' && (
          <div style={{ padding: '12px 16px', backgroundColor: '#fffbeb', border: '1px solid #fde68a', borderRadius: '10px', marginBottom: '14px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
            <div style={{ fontSize: '13px', color: '#92400e' }}>
              当前处于<strong>待核验队列</strong>：外部工作流（n8n / Dify）或草稿收录的内容会先进入这里，点击「核验发布」后才会出现在公开精选与分类统计中。
            </div>
            <button
              type="button"
              onClick={() => setReviewStatusTab('published')}
              style={{ fontSize: '12px', padding: '5px 10px', borderRadius: '6px', border: '1px solid #d97706', backgroundColor: '#fff', color: '#92400e', cursor: 'pointer' }}
            >
              返回已发布精选
            </button>
          </div>
        )}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px', marginBottom: '14px' }}>
          <h2 style={{ fontSize: '16px', fontWeight: '600', margin: 0 }}>
            {reviewStatusTab === 'pending_review' ? '待核验队列 · ' : ''}
            {selectedCategory ? selectedCategory.name : '全部大类'}
            {selectedTag ? ` / #${selectedTag}` : ''}
            （{loading ? '加载中...' : resources.length}）
          </h2>
          <div style={{ display: 'flex', gap: '6px', alignItems: 'center', fontSize: '12px' }}>
            <span style={{ color: '#64748b' }}>排序：</span>
            <button
              type="button"
              onClick={() => setSortBy('latest')}
              style={{ padding: '4px 10px', borderRadius: '6px', border: '1px solid #cbd5e1', cursor: 'pointer', backgroundColor: sortBy === 'latest' ? '#0f172a' : '#fff', color: sortBy === 'latest' ? '#fff' : '#334155' }}
            >
              最新收录
            </button>
            <button
              type="button"
              onClick={() => setSortBy('rating')}
              style={{ padding: '4px 10px', borderRadius: '6px', border: '1px solid #cbd5e1', cursor: 'pointer', backgroundColor: sortBy === 'rating' ? '#0f172a' : '#fff', color: sortBy === 'rating' ? '#fff' : '#334155' }}
            >
              评分最高
            </button>
          </div>
        </div>
        {appliedQuery && <p style={{ fontSize: '13px', marginBottom: '12px' }}>搜索关键词：{appliedQuery}</p>}
        {resources.length === 0 && !loading && !loadError ? (
          <div style={{ textAlign: 'center', padding: '40px', color: '#9ca3af', border: '1px dashed #d1d5db', borderRadius: '10px' }}>
            当前条件下没有内容。你可以切换大类或标签，或展开上方收录表单添加内容。
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '16px' }}>
            {resources.map((item) => (
              <div
                key={item.id}
                style={{ border: '1px solid #e5e7eb', borderRadius: '10px', padding: '16px', backgroundColor: '#fff', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}
              >
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', marginBottom: '8px', flexWrap: 'wrap' }}>
                    <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                      <span style={{ fontSize: '11px', padding: '2px 8px', borderRadius: '6px', backgroundColor: '#f1f5f9', color: '#334155', fontWeight: 500 }}>
                        {CONTENT_TYPE_LABELS[item.content_type] ?? item.content_type}
                      </span>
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
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginBottom: '10px' }}>
                    {item.tags.map((tag, idx) => (
                      <button
                        type="button"
                        key={idx}
                        aria-pressed={selectedTag === tag}
                        onClick={() => handleCardTagClick(tag)}
                        style={{ ...tagButtonStyle(selectedTag === tag), fontSize: '12px', padding: '2px 8px' }}
                      >
                        #{tag}
                      </button>
                    ))}
                  </div>
                  <div style={{ marginBottom: '10px', padding: '8px 10px', backgroundColor: '#f8fafc', borderRadius: '8px' }}>
                    <StarRatingControl
                      item={item}
                      disabled={ratingLoadingId === item.id || currentUserId === null}
                      onRate={(score) => handleRateResource(item.id, score)}
                      onClear={() => handleClearRating(item.id)}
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
                        onClick={() => setSelectedItem(item)}
                        style={{ fontSize: '12px', color: '#2563eb', background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                      >
                        {item.display_mode === 'full_text' ? '阅读全文' : item.content ? '站内阅读' : '查看详情'}
                      </button>
                      {item.review_status === 'pending_review' && (
                        <button
                          type="button"
                          disabled={approvingId === item.id}
                          onClick={() => handleApproveResource(item.id)}
                          style={{ fontSize: '12px', color: '#047857', background: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: '6px', cursor: 'pointer', padding: '2px 8px', fontWeight: 600 }}
                        >
                          {approvingId === item.id ? '发布中...' : '核验发布'}
                        </button>
                      )}
                      <button
                        onClick={() => startEditResource(item)}
                        style={{ fontSize: '12px', color: '#475569', background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                      >
                        编辑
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
              <div>
                <div style={{ display: 'flex', gap: '8px', marginBottom: '8px', alignItems: 'center' }}>
                  <span style={{ fontSize: '12px', padding: '2px 8px', borderRadius: '6px', backgroundColor: '#f1f5f9', color: '#334155', fontWeight: 500 }}>
                    {CONTENT_TYPE_LABELS[selectedItem.content_type] ?? selectedItem.content_type}
                  </span>
                  {selectedItem.author && (
                    <span style={{ fontSize: '12px', color: '#64748b' }}>作者/来源：{selectedItem.author}</span>
                  )}
                </div>
                <h2 style={{ fontSize: '20px', fontWeight: 'bold', margin: 0 }}>{selectedItem.title}</h2>
              </div>
              <button
                onClick={() => setSelectedItem(null)}
                style={{ fontSize: '18px', background: 'none', border: 'none', cursor: 'pointer', color: '#6b7280' }}
              >
                ✕
              </button>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '12px', color: '#6b7280', marginBottom: '12px', gap: '8px', flexWrap: 'wrap' }}>
              <span>
                收录时间：{selectedItem.created_at}
                {selectedItem.curation_source !== 'manual' && ` · 来源：${selectedItem.curation_source === 'workflow' ? '工作流采集' : 'AI 草稿'}`}
              </span>
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                {selectedItem.review_status === 'pending_review' && (
                  <button
                    type="button"
                    disabled={approvingId === selectedItem.id}
                    onClick={() => handleApproveResource(selectedItem.id)}
                    style={{ fontSize: '12px', color: '#fff', background: '#059669', border: 'none', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer', fontWeight: 600 }}
                  >
                    {approvingId === selectedItem.id ? '发布中...' : '核验发布'}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => startEditResource(selectedItem)}
                  style={{ fontSize: '12px', color: '#2563eb', background: '#eff6ff', border: 'none', borderRadius: '6px', padding: '4px 10px', cursor: 'pointer' }}
                >
                  编辑内容
                </button>
              </div>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginBottom: '16px' }}>
              {selectedItem.tags.map((tag, idx) => (
                <span key={idx} style={{ fontSize: '12px', padding: '2px 8px', borderRadius: '999px', backgroundColor: '#eff6ff', color: '#1d4ed8' }}>
                  #{tag}
                </span>
              ))}
            </div>

            <div style={{ padding: '12px 14px', backgroundColor: '#f8fafc', borderLeft: '3px solid #2563eb', borderRadius: '6px', marginBottom: '16px' }}>
              <div style={{ fontSize: '12px', fontWeight: 600, color: '#1e40af', marginBottom: '4px' }}>内容介绍 / 推荐理由</div>
              <div style={{ fontSize: '14px', color: '#334155', lineHeight: '1.6' }}>{selectedItem.summary}</div>
            </div>

            {selectedItem.content && (
              <div style={{ padding: '16px 18px', backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '10px', marginBottom: '16px' }}>
                <MarkdownRenderer text={selectedItem.content} />
              </div>
            )}

            {selectedItem.display_mode === 'link_only' ? (
              <div style={{ padding: '14px 16px', backgroundColor: '#fffbeb', border: '1px solid #fde68a', borderRadius: '8px', marginBottom: '16px' }}>
                <p style={{ margin: '0 0 10px 0', fontSize: '13px', color: '#92400e', lineHeight: '1.6' }}>
                  {selectedItem.content
                    ? '以上为站内精读脉络；受限于版权或视频形式，完整原内容请前往原平台查看：'
                    : '受限于版权或内容形式，站内仅展示内容介绍，请前往原平台完整阅读或观看：'}
                </p>
                {selectedItem.source_url && (
                  <a
                    href={selectedItem.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ display: 'inline-block', padding: '8px 16px', backgroundColor: '#2563eb', color: '#fff', borderRadius: '8px', textDecoration: 'none', fontSize: '14px', fontWeight: 500 }}
                  >
                    前往原文阅读 / 观看 ↗
                  </a>
                )}
              </div>
            ) : null}

            {selectedItem.display_mode === 'full_text' && selectedItem.source_url && (
              <div style={{ borderTop: '1px solid #e5e7eb', paddingTop: '12px', marginBottom: '16px', fontSize: '13px' }}>
                原文链接：
                <a href={selectedItem.source_url} target="_blank" rel="noopener noreferrer" style={{ color: '#2563eb' }}>
                  {selectedItem.source_url} ↗
                </a>
              </div>
            )}

            <div style={{ borderTop: '1px solid #e5e7eb', paddingTop: '14px', backgroundColor: '#f8fafc', padding: '12px 14px', borderRadius: '8px', marginBottom: '18px' }}>
              <StarRatingControl
                item={selectedItem}
                disabled={ratingLoadingId === selectedItem.id || currentUserId === null}
                onRate={(score) => handleRateResource(selectedItem.id, score)}
                onClear={() => handleClearRating(selectedItem.id)}
              />
            </div>

            <div style={{ borderTop: '1px solid #e5e7eb', paddingTop: '16px' }}>
              <h3 style={{ fontSize: '15px', fontWeight: 600, margin: '0 0 12px 0', color: '#111827' }}>
                读者评论与感悟（{selectedItem.comment_count}）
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
      )}
    </div>
  );
}

interface StarRatingControlProps {
  item: ResourceItem;
  disabled: boolean;
  onRate: (score: number) => void;
  onClear: () => void;
  compact?: boolean;
}

function StarRatingControl({ item, disabled, onRate, onClear, compact }: StarRatingControlProps) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: compact ? '12px' : '13px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '6px' }}>
        <span style={{ color: '#334155', fontWeight: 500 }}>
          {item.rating_count > 0 && item.avg_score !== null
            ? `★ ${item.avg_score.toFixed(1)} 分（${item.rating_count} 人评分）`
            : '暂无评分'}
        </span>
        {item.my_score !== null && (
          <span style={{ color: '#2563eb', fontWeight: 500 }}>我的评分：{item.my_score} 分</span>
        )}
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '4px', flexWrap: 'wrap' }}>
        <span style={{ color: '#64748b', marginRight: '4px' }}>
          {item.my_score !== null ? '修改评分：' : '点击评分：'}
        </span>
        {[1, 2, 3, 4, 5].map((star) => {
          const active = item.my_score !== null && star <= item.my_score;
          return (
            <button
              key={star}
              type="button"
              disabled={disabled}
              aria-label={`评分 ${star} 星`}
              onClick={() => onRate(star)}
              style={{
                border: 'none',
                background: 'none',
                cursor: disabled ? 'not-allowed' : 'pointer',
                padding: '0 2px',
                fontSize: compact ? '16px' : '18px',
                lineHeight: 1,
                color: active ? '#f59e0b' : '#cbd5e1',
              }}
            >
              ★
            </button>
          );
        })}
        {item.my_score !== null && (
          <button
            type="button"
            disabled={disabled}
            onClick={onClear}
            style={{ marginLeft: '6px', fontSize: '11px', color: '#64748b', background: 'none', border: 'none', cursor: 'pointer', textDecoration: 'underline', padding: 0 }}
          >
            撤回
          </button>
        )}
      </div>
    </div>
  );
}

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const tokenRegex = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^)]+\))/g;
  const parts = text.split(tokenRegex);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={idx} style={{ color: '#0f172a' }}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={idx} style={{ backgroundColor: '#f1f5f9', padding: '1px 5px', borderRadius: '4px', fontSize: '0.9em', fontFamily: 'ui-monospace, monospace' }}>
          {part.slice(1, -1)}
        </code>
      );
    }
    const linkMatch = part.match(/^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/);
    if (linkMatch) {
      return (
        <a key={idx} href={linkMatch[2]} target="_blank" rel="noopener noreferrer" style={{ color: '#2563eb' }}>
          {linkMatch[1]}
        </a>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function MarkdownRenderer({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    if (trimmed.startsWith('```')) {
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      i += 1;
      blocks.push(
        <pre key={`code-${i}`} style={{ backgroundColor: '#0f172a', color: '#e2e8f0', padding: '12px 14px', borderRadius: '8px', overflowX: 'auto', fontSize: '13px', lineHeight: 1.5, margin: '10px 0' }}>
          <code>{codeLines.join('\n')}</code>
        </pre>
      );
      continue;
    }

    const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const fontSize = level === 1 ? '19px' : level === 2 ? '17px' : level === 3 ? '15px' : '14px';
      blocks.push(
        <div key={`h-${i}`} style={{ fontSize, fontWeight: 700, color: '#0f172a', margin: '16px 0 8px 0', lineHeight: 1.4 }}>
          {renderInlineMarkdown(headingMatch[2])}
        </div>
      );
      i += 1;
      continue;
    }

    if (trimmed.startsWith('>')) {
      const quoteLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ''));
        i += 1;
      }
      blocks.push(
        <blockquote key={`q-${i}`} style={{ margin: '10px 0', padding: '8px 14px', borderLeft: '3px solid #94a3b8', backgroundColor: '#f8fafc', color: '#475569', borderRadius: '0 6px 6px 0', fontSize: '14px', lineHeight: 1.7 }}>
          {quoteLines.map((ql, qi) => (
            <div key={qi}>{renderInlineMarkdown(ql)}</div>
          ))}
        </blockquote>
      );
      continue;
    }

    if (/^[-*]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`} style={{ margin: '8px 0', paddingLeft: '20px', color: '#334155', fontSize: '14px', lineHeight: 1.75 }}>
          {items.map((it, li) => (
            <li key={li} style={{ marginBottom: '4px' }}>{renderInlineMarkdown(it)}</li>
          ))}
        </ul>
      );
      continue;
    }

    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ol key={`ol-${i}`} style={{ margin: '8px 0', paddingLeft: '20px', color: '#334155', fontSize: '14px', lineHeight: 1.75 }}>
          {items.map((it, li) => (
            <li key={li} style={{ marginBottom: '4px' }}>{renderInlineMarkdown(it)}</li>
          ))}
        </ol>
      );
      continue;
    }

    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith('#') &&
      !lines[i].trim().startsWith('>') &&
      !lines[i].trim().startsWith('```') &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim());
      i += 1;
    }
    blocks.push(
      <p key={`p-${i}`} style={{ margin: '0 0 12px 0', fontSize: '15px', lineHeight: 1.8, color: '#1e293b' }}>
        {renderInlineMarkdown(paraLines.join(' '))}
      </p>
    );
  }

  return <div>{blocks}</div>;
}

function categoryButtonStyle(active: boolean): React.CSSProperties {
  return {
    border: `1px solid ${active ? '#0f172a' : '#cbd5e1'}`,
    borderRadius: '10px',
    padding: '8px 16px',
    cursor: 'pointer',
    fontWeight: active ? 600 : 500,
    backgroundColor: active ? '#0f172a' : '#fff',
    color: active ? '#fff' : '#334155',
  };
}

function tagButtonStyle(active: boolean): React.CSSProperties {
  return {
    border: `1px solid ${active ? '#2563eb' : '#cbd5e1'}`,
    borderRadius: '999px',
    padding: '6px 12px',
    cursor: 'pointer',
    backgroundColor: active ? '#2563eb' : '#fff',
    color: active ? '#fff' : '#334155',
  };
}
