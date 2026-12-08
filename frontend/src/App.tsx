import React, { useEffect, useRef, useState } from 'react';
import { requestJson, STORAGE_USER_KEY } from './api';
import { CategoryTagNav } from './components/CategoryTagNav';
import { DilemmaMatcher } from './components/DilemmaMatcher';
import { FeedCurationPanel } from './components/FeedCurationPanel';
import { HeaderBar } from './components/HeaderBar';
import { ReadingModal } from './components/ReadingModal';
import { ResourceFormSection } from './components/ResourceFormSection';
import { ResourceList } from './components/ResourceList';
import type {
  BookmarkCounts,
  BookmarkFilter,
  BookmarkStatus,
  BookmarkSummary,
  CategoryItem,
  RatingSummary,
  ResourceItem,
  ReviewStatus,
  TagItem,
  UserItem,
} from './types';
import { buildUrlSearch, parseUrlState } from './urlState';

export default function App() {
  const [initialUrlState] = useState(() => parseUrlState());
  const pendingDeepLinkRef = useRef<number | null>(initialUrlState.resourceId);
  const skipNextPushRef = useRef(true);

  const [users, setUsers] = useState<UserItem[]>([]);
  const [currentUserId, setCurrentUserId] = useState<number | null>(() => {
    const saved = localStorage.getItem(STORAGE_USER_KEY);
    const parsed = saved ? Number(saved) : NaN;
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
  });

  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [tags, setTags] = useState<TagItem[]>([]);
  const [resources, setResources] = useState<ResourceItem[]>([]);

  const [selectedCategoryId, setSelectedCategoryId] = useState<number | null>(initialUrlState.categoryId);
  const [selectedTag, setSelectedTag] = useState<string | null>(initialUrlState.tag);
  const [searchQuery, setSearchQuery] = useState(initialUrlState.query);
  const [appliedQuery, setAppliedQuery] = useState(initialUrlState.query);
  const [sortBy, setSortBy] = useState<'latest' | 'rating'>(initialUrlState.sortBy);
  const [reviewStatusTab, setReviewStatusTab] = useState<ReviewStatus>(initialUrlState.reviewStatusTab);
  const [bookmarkFilter, setBookmarkFilter] = useState<BookmarkFilter>(initialUrlState.bookmarkFilter);
  const [pendingCount, setPendingCount] = useState(0);
  const [bookmarkCounts, setBookmarkCounts] = useState<BookmarkCounts>({ total: 0, to_read: 0, done: 0 });
  const [approvingId, setApprovingId] = useState<number | null>(null);

  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState('');

  const [formOpen, setFormOpen] = useState(false);
  const [editingResource, setEditingResource] = useState<ResourceItem | null>(null);
  const [selectedItem, setSelectedItem] = useState<ResourceItem | null>(null);
  const [ratingLoadingId, setRatingLoadingId] = useState<number | null>(null);
  const [bookmarkLoadingId, setBookmarkLoadingId] = useState<number | null>(null);

  const fetchUsers = async (): Promise<number | null> => {
    const data = await requestJson<UserItem[]>('/users', undefined, '获取用户失败');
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
    const [catData, tagData] = await Promise.all([
      requestJson<CategoryItem[]>('/categories', undefined, '获取大类失败'),
      requestJson<TagItem[]>(`/tags${categoryId !== null ? `?category_id=${categoryId}` : ''}`, undefined, '获取标签失败'),
    ]);
    setCategories(catData);
    setTags(tagData);
  };

  const fetchPendingCount = async () => {
    try {
      const data = await requestJson<{ pending_count: number }>('/resources/pending-count');
      setPendingCount(data.pending_count ?? 0);
    } catch {
      // ignore non-critical badge refresh errors
    }
  };

  const fetchBookmarkCounts = async (userId: number | null) => {
    if (userId === null) {
      setBookmarkCounts({ total: 0, to_read: 0, done: 0 });
      return;
    }
    try {
      const data = await requestJson<BookmarkCounts>(`/bookmarks/summary?user_id=${userId}`);
      setBookmarkCounts(data);
    } catch {
      // ignore non-critical badge refresh errors
    }
  };

  const fetchResources = async (
    categoryId: number | null,
    tag: string | null,
    query: string,
    userId: number | null,
    sort: 'latest' | 'rating',
    status: ReviewStatus,
    bmFilter: BookmarkFilter
  ): Promise<ResourceItem[]> => {
    const params = new URLSearchParams();
    if (categoryId !== null) params.set('category_id', String(categoryId));
    if (tag) params.set('tag', tag);
    if (query.trim()) params.set('q', query.trim());
    if (userId !== null) params.set('user_id', String(userId));
    if (sort === 'rating') params.set('sort', 'rating');
    params.set('status', status);
    if (bmFilter !== 'none') params.set('bookmark', bmFilter);
    const qs = params.toString();
    const data = await requestJson<ResourceItem[]>(`/resources${qs ? `?${qs}` : ''}`, undefined, '获取列表失败');
    setResources(data);
    return data;
  };

  const resolveDeepLinkIfNeeded = async (loadedItems: ResourceItem[], userId: number | null) => {
    const targetId = pendingDeepLinkRef.current;
    if (targetId === null) {
      setSelectedItem((prev) => (prev ? loadedItems.find((d) => d.id === prev.id) ?? prev : null));
      return;
    }
    const matched = loadedItems.find((d) => d.id === targetId);
    if (matched) {
      pendingDeepLinkRef.current = null;
      setSelectedItem(matched);
      return;
    }
    try {
      const userQs = userId !== null ? `?user_id=${userId}` : '';
      const single = await requestJson<ResourceItem>(`/resources/${targetId}${userQs}`);
      pendingDeepLinkRef.current = null;
      setSelectedItem(single);
    } catch {
      pendingDeepLinkRef.current = null;
      setSelectedItem(null);
    }
  };

  const loadAll = async (
    categoryId = selectedCategoryId,
    tag = selectedTag,
    query = appliedQuery,
    userId = currentUserId,
    sort = sortBy,
    status = reviewStatusTab,
    bmFilter = bookmarkFilter
  ) => {
    setLoading(true);
    setLoadError('');
    try {
      const resolvedUserId = userId ?? (await fetchUsers());
      if (users.length === 0 && userId !== null) {
        await fetchUsers();
      }
      const [, loadedResources] = await Promise.all([
        fetchNavigation(categoryId),
        fetchResources(categoryId, tag, query, resolvedUserId, sort, status, bmFilter),
        fetchPendingCount(),
        fetchBookmarkCounts(resolvedUserId),
      ]);
      await resolveDeepLinkIfNeeded(loadedResources, resolvedUserId);
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : '获取数据失败，请检查后端连接');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll(
      selectedCategoryId,
      selectedTag,
      appliedQuery,
      currentUserId,
      sortBy,
      reviewStatusTab,
      bookmarkFilter
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCategoryId, selectedTag, appliedQuery, currentUserId, sortBy, reviewStatusTab, bookmarkFilter]);

  // 同步当前筛选条件与直达文章 ID 到 URL Query
  const activeUrlResourceId = selectedItem?.id ?? pendingDeepLinkRef.current;
  useEffect(() => {
    const nextSearch = buildUrlSearch({
      categoryId: selectedCategoryId,
      tag: selectedTag,
      query: appliedQuery,
      sortBy,
      reviewStatusTab,
      bookmarkFilter,
      resourceId: activeUrlResourceId,
    });
    if (nextSearch !== window.location.search) {
      const nextUrl = `${window.location.pathname}${nextSearch}${window.location.hash}`;
      if (skipNextPushRef.current) {
        window.history.replaceState(null, '', nextUrl);
      } else {
        window.history.pushState(null, '', nextUrl);
      }
    }
    skipNextPushRef.current = false;
  }, [
    selectedCategoryId,
    selectedTag,
    appliedQuery,
    sortBy,
    reviewStatusTab,
    bookmarkFilter,
    activeUrlResourceId,
  ]);

  // 支持浏览器前进/后退
  useEffect(() => {
    const handlePopState = () => {
      const next = parseUrlState(window.location.search);
      skipNextPushRef.current = true;
      setSelectedCategoryId(next.categoryId);
      setSelectedTag(next.tag);
      setSearchQuery(next.query);
      setAppliedQuery(next.query);
      setSortBy(next.sortBy);
      setReviewStatusTab(next.reviewStatusTab);
      setBookmarkFilter(next.bookmarkFilter);
      if (next.resourceId === null) {
        pendingDeepLinkRef.current = null;
        setSelectedItem(null);
      } else {
        pendingDeepLinkRef.current = next.resourceId;
        const userQs = currentUserId !== null ? `?user_id=${currentUserId}` : '';
        requestJson<ResourceItem>(`/resources/${next.resourceId}${userQs}`)
          .then((item) => {
            pendingDeepLinkRef.current = null;
            setSelectedItem(item);
          })
          .catch(() => {
            pendingDeepLinkRef.current = null;
            setSelectedItem(null);
          });
      }
    };
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, [currentUserId]);

  const selectedCategory = categories.find((c) => c.id === selectedCategoryId) ?? null;

  const handleSelectCategory = (categoryId: number | null) => {
    setSelectedCategoryId(categoryId);
    setSelectedTag(null);
  };

  const handleCardTagClick = (tagName: string) => {
    if (selectedCategoryId !== null && !tags.some((t) => t.name === tagName)) {
      setSelectedCategoryId(null);
    }
    setSelectedTag(tagName);
  };

  const handleCreateCategory = async (name: string) => {
    try {
      await requestJson<CategoryItem>(
        '/categories',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name }),
        },
        '创建大类失败'
      );
      await fetchNavigation(selectedCategoryId);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '创建大类失败');
      throw err;
    }
  };

  const handleCreateTag = async (payload: { name: string; description: string; category_ids: number[] }) => {
    try {
      await requestJson<TagItem>(
        '/tags',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
        '创建标签失败'
      );
      await loadAll(selectedCategoryId, selectedTag, appliedQuery);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '创建标签失败');
      throw err;
    }
  };

  const handleSaveTagCategories = async (tagId: number, categoryIds: number[]) => {
    try {
      await requestJson<TagItem>(
        `/tags/${tagId}/categories`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ category_ids: categoryIds }),
        },
        '保存标签归属失败'
      );
      await loadAll(selectedCategoryId, selectedTag, appliedQuery);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '保存标签归属失败');
      throw err;
    }
  };

  const handleSaveTagDescription = async (tagId: number, description: string) => {
    try {
      await requestJson<TagItem>(
        `/tags/${tagId}`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ description }),
        },
        '保存标签定义失败'
      );
      await fetchNavigation(selectedCategoryId);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '保存标签定义失败');
      throw err;
    }
  };

  const handleSwitchUser = (userId: number) => {
    setCurrentUserId(userId);
    localStorage.setItem(STORAGE_USER_KEY, String(userId));
  };

  const handleCreateUser = async (username: string) => {
    try {
      const user = await requestJson<UserItem>(
        '/users',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username }),
        },
        '切换用户失败'
      );
      await fetchUsers();
      handleSwitchUser(user.id);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '切换用户失败');
      throw err;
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
      const data = await requestJson<RatingSummary>(
        `/resources/${resourceId}/rating`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ user_id: currentUserId, score }),
        },
        '评分失败'
      );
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
      const data = await requestJson<RatingSummary>(
        `/resources/${resourceId}/rating?user_id=${currentUserId}`,
        { method: 'DELETE' },
        '取消评分失败'
      );
      applyRatingUpdate(data);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '取消评分失败');
    } finally {
      setRatingLoadingId(null);
    }
  };

  const applyBookmarkUpdate = (summaryData: BookmarkSummary) => {
    const patch = (item: ResourceItem): ResourceItem =>
      item.id === summaryData.resource_id
        ? {
            ...item,
            bookmark_status: summaryData.bookmark_status,
            bookmark_note: summaryData.bookmark_note,
            bookmark_updated_at: summaryData.bookmark_updated_at,
          }
        : item;
    setResources((prev) => {
      const updated = prev.map(patch);
      if (bookmarkFilter === 'none') return updated;
      return updated.filter((item) => {
        if (bookmarkFilter === 'all') return item.bookmark_status !== null;
        return item.bookmark_status === bookmarkFilter;
      });
    });
    setSelectedItem((prev) => (prev ? patch(prev) : null));
  };

  const handleUpsertBookmark = async (resourceId: number, status: BookmarkStatus, note: string) => {
    if (currentUserId === null) return;
    setBookmarkLoadingId(resourceId);
    try {
      const data = await requestJson<BookmarkSummary>(
        `/resources/${resourceId}/bookmark`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ user_id: currentUserId, status, note }),
        },
        '更新收藏状态失败'
      );
      applyBookmarkUpdate(data);
      await fetchBookmarkCounts(currentUserId);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '更新收藏状态失败');
    } finally {
      setBookmarkLoadingId(null);
    }
  };

  const handleRemoveBookmark = async (resourceId: number) => {
    if (currentUserId === null) return;
    setBookmarkLoadingId(resourceId);
    try {
      const data = await requestJson<BookmarkSummary>(
        `/resources/${resourceId}/bookmark?user_id=${currentUserId}`,
        { method: 'DELETE' },
        '取消收藏失败'
      );
      applyBookmarkUpdate(data);
      await fetchBookmarkCounts(currentUserId);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '取消收藏失败');
    } finally {
      setBookmarkLoadingId(null);
    }
  };

  const adjustCommentCount = (resourceId: number, delta: number) => {
    const patch = (item: ResourceItem): ResourceItem =>
      item.id === resourceId
        ? { ...item, comment_count: Math.max(0, item.comment_count + delta) }
        : item;
    setResources((prev) => prev.map(patch));
    setSelectedItem((prev) => (prev ? patch(prev) : null));
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('确定要删除这篇文章吗？')) return;
    try {
      await requestJson<{ message: string; id: number }>(`/resources/${id}`, { method: 'DELETE' }, '删除失败');
      if (selectedItem?.id === id) setSelectedItem(null);
      await loadAll(selectedCategoryId, selectedTag, appliedQuery);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '删除失败，请检查后端连接');
    }
  };

  const handleApproveResource = async (id: number) => {
    setApprovingId(id);
    try {
      const qs = currentUserId !== null ? `?user_id=${currentUserId}` : '';
      await requestJson<ResourceItem>(`/resources/${id}/approve${qs}`, { method: 'POST' }, '核验发布失败');
      if (selectedItem?.id === id) setSelectedItem(null);
      await loadAll(selectedCategoryId, selectedTag, appliedQuery, currentUserId, sortBy, reviewStatusTab, bookmarkFilter);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '核验发布失败');
    } finally {
      setApprovingId(null);
    }
  };

  const handleStartEditResource = (item: ResourceItem) => {
    setEditingResource(item);
    setSelectedItem(null);
    setFormOpen(true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCancelEdit = () => {
    setEditingResource(null);
    setFormOpen(false);
  };

  const handleResourceSaved = async (isEditing: boolean) => {
    setEditingResource(null);
    if (isEditing) {
      setFormOpen(false);
      await loadAll(selectedCategoryId, selectedTag, appliedQuery);
    } else {
      setSearchQuery('');
      setAppliedQuery('');
      setSelectedTag(null);
      await loadAll(selectedCategoryId, null, '');
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setAppliedQuery(searchQuery.trim());
  };

  const handleToggleBookmarkTab = () => {
    setBookmarkFilter((prev) => {
      if (prev === 'none') {
        setReviewStatusTab('published');
        return 'all';
      }
      return 'none';
    });
  };

  const handleToggleReviewTab = () => {
    setReviewStatusTab((prev) => {
      if (prev === 'published') {
        setBookmarkFilter('none');
        return 'pending_review';
      }
      return 'published';
    });
  };

  const handleOpenResourceById = async (resourceId: number) => {
    const existing = resources.find((r) => r.id === resourceId);
    if (existing) {
      setSelectedItem(existing);
      return;
    }
    try {
      const userQs = currentUserId !== null ? `?user_id=${currentUserId}` : '';
      const item = await requestJson<ResourceItem>(`/resources/${resourceId}${userQs}`, undefined, '读取内容失败');
      setSelectedItem(item);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : '读取原文失败');
    }
  };

  return (
    <div style={{ maxWidth: '960px', margin: '0 auto', padding: '24px', fontFamily: 'system-ui, sans-serif', color: '#1f2937' }}>
      <HeaderBar
        reviewStatusTab={reviewStatusTab}
        pendingCount={pendingCount}
        onToggleReviewTab={handleToggleReviewTab}
        bookmarkFilter={bookmarkFilter}
        bookmarkTotal={bookmarkCounts.total}
        onToggleBookmarkTab={handleToggleBookmarkTab}
        users={users}
        currentUserId={currentUserId}
        onSwitchUser={handleSwitchUser}
        onCreateUser={handleCreateUser}
      />

      <CategoryTagNav
        categories={categories}
        tags={tags}
        selectedCategoryId={selectedCategoryId}
        selectedTag={selectedTag}
        loading={loading}
        loadError={loadError}
        onSelectCategory={handleSelectCategory}
        onSelectTag={setSelectedTag}
        onCreateCategory={handleCreateCategory}
        onCreateTag={handleCreateTag}
        onSaveTagCategories={handleSaveTagCategories}
        onSaveTagDescription={handleSaveTagDescription}
      />

      {loadError && (
        <div role="alert" style={{ padding: '16px', background: '#fff1f2', marginBottom: '20px', borderRadius: '8px' }}>
          内容加载失败：{loadError}。请确认后端和数据库已启动。
          <button type="button" onClick={() => loadAll()} style={{ marginLeft: '12px' }}>
            重新加载
          </button>
        </div>
      )}

      <DilemmaMatcher
        currentUserId={currentUserId}
        onSelectTag={handleCardTagClick}
        onOpenResource={setSelectedItem}
        onOpenResourceById={handleOpenResourceById}
      />

      {/* 次要入口：关键词搜索 */}
      <section className="jade-panel" style={{ padding: '16px 20px', marginBottom: '28px' }}>
        <form onSubmit={handleSearch} style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
          <input
            type="text"
            className="jade-input"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="在当前条件下搜索"
            placeholder="在当前大类/标签下搜索标题、摘要或正文（支持空格多词）..."
            style={{ flex: 1, minWidth: '220px', padding: '10px 14px', fontSize: '14px' }}
          />
          <button
            type="submit"
            className="jade-btn-primary"
            style={{ padding: '10px 20px' }}
          >
            搜索
          </button>
          {(searchQuery || appliedQuery) && (
            <button
              type="button"
              className="jade-btn"
              onClick={() => {
                setSearchQuery('');
                setAppliedQuery('');
              }}
              style={{ padding: '10px 16px' }}
            >
              重置
            </button>
          )}
        </form>
      </section>

      <ResourceFormSection
        key={`${editingResource?.id ?? 'new'}-${selectedCategoryId ?? 'all'}`}
        formOpen={formOpen}
        editingResource={editingResource}
        categories={categories}
        selectedCategory={selectedCategory}
        selectedCategoryId={selectedCategoryId}
        currentUserId={currentUserId}
        onToggleOpen={() => setFormOpen((prev) => !prev)}
        onCancelEdit={handleCancelEdit}
        onSaved={handleResourceSaved}
      />

      <FeedCurationPanel
        categories={categories}
        onSynced={async () => {
          await fetchPendingCount();
          if (reviewStatusTab === 'pending_review') {
            await loadAll(selectedCategoryId, selectedTag, appliedQuery);
          }
        }}
        onOpenPendingQueue={() => {
          setBookmarkFilter('none');
          setReviewStatusTab('pending_review');
        }}
      />

      <ResourceList
        reviewStatusTab={reviewStatusTab}
        onBackToPublished={() => setReviewStatusTab('published')}
        bookmarkFilter={bookmarkFilter}
        bookmarkCounts={bookmarkCounts}
        onChangeBookmarkFilter={setBookmarkFilter}
        selectedCategory={selectedCategory}
        selectedTag={selectedTag}
        appliedQuery={appliedQuery}
        loading={loading}
        loadError={loadError}
        resources={resources}
        sortBy={sortBy}
        onChangeSort={setSortBy}
        currentUserId={currentUserId}
        ratingLoadingId={ratingLoadingId}
        bookmarkLoadingId={bookmarkLoadingId}
        approvingId={approvingId}
        onCardTagClick={handleCardTagClick}
        onRateResource={handleRateResource}
        onClearRating={handleClearRating}
        onUpsertBookmark={handleUpsertBookmark}
        onRemoveBookmark={handleRemoveBookmark}
        onOpenModal={setSelectedItem}
        onApproveResource={handleApproveResource}
        onEditResource={handleStartEditResource}
        onDeleteResource={handleDelete}
      />

      {selectedItem && (
        <ReadingModal
          key={selectedItem.id}
          item={selectedItem}
          currentUserId={currentUserId}
          ratingLoading={ratingLoadingId === selectedItem.id}
          bookmarkLoading={bookmarkLoadingId === selectedItem.id}
          approving={approvingId === selectedItem.id}
          onClose={() => {
            pendingDeepLinkRef.current = null;
            setSelectedItem(null);
          }}
          onApprove={handleApproveResource}
          onEdit={handleStartEditResource}
          onRate={handleRateResource}
          onClearRating={handleClearRating}
          onUpsertBookmark={handleUpsertBookmark}
          onRemoveBookmark={handleRemoveBookmark}
          onAdjustCommentCount={adjustCommentCount}
        />
      )}
    </div>
  );
}
