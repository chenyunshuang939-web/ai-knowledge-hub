import React, { useEffect, useState } from 'react';
import { requestJson, STORAGE_USER_KEY } from './api';
import { CategoryTagNav } from './components/CategoryTagNav';
import { DilemmaMatcher } from './components/DilemmaMatcher';
import { HeaderBar } from './components/HeaderBar';
import { ReadingModal } from './components/ReadingModal';
import { ResourceFormSection } from './components/ResourceFormSection';
import { ResourceList } from './components/ResourceList';
import type {
  CategoryItem,
  RatingSummary,
  ResourceItem,
  ReviewStatus,
  TagItem,
  UserItem,
} from './types';

export default function App() {
  const [users, setUsers] = useState<UserItem[]>([]);
  const [currentUserId, setCurrentUserId] = useState<number | null>(() => {
    const saved = localStorage.getItem(STORAGE_USER_KEY);
    const parsed = saved ? Number(saved) : NaN;
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
  });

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

  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState('');

  const [formOpen, setFormOpen] = useState(false);
  const [editingResource, setEditingResource] = useState<ResourceItem | null>(null);
  const [selectedItem, setSelectedItem] = useState<ResourceItem | null>(null);
  const [ratingLoadingId, setRatingLoadingId] = useState<number | null>(null);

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
    const data = await requestJson<ResourceItem[]>(`/resources${qs ? `?${qs}` : ''}`, undefined, '获取列表失败');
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
      await loadAll(selectedCategoryId, selectedTag, appliedQuery, currentUserId, sortBy, reviewStatusTab);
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

  return (
    <div style={{ maxWidth: '960px', margin: '0 auto', padding: '24px', fontFamily: 'system-ui, sans-serif', color: '#1f2937' }}>
      <HeaderBar
        reviewStatusTab={reviewStatusTab}
        pendingCount={pendingCount}
        onToggleReviewTab={() => setReviewStatusTab((prev) => (prev === 'published' ? 'pending_review' : 'published'))}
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
      />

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

      <ResourceFormSection
        key={editingResource?.id ?? 'new'}
        formOpen={formOpen}
        editingResource={editingResource}
        selectedCategory={selectedCategory}
        selectedCategoryId={selectedCategoryId}
        currentUserId={currentUserId}
        onToggleOpen={() => setFormOpen((prev) => !prev)}
        onCancelEdit={handleCancelEdit}
        onSaved={handleResourceSaved}
      />

      <ResourceList
        reviewStatusTab={reviewStatusTab}
        onBackToPublished={() => setReviewStatusTab('published')}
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
        approvingId={approvingId}
        onCardTagClick={handleCardTagClick}
        onRateResource={handleRateResource}
        onClearRating={handleClearRating}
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
          approving={approvingId === selectedItem.id}
          onClose={() => setSelectedItem(null)}
          onApprove={handleApproveResource}
          onEdit={handleStartEditResource}
          onRate={handleRateResource}
          onClearRating={handleClearRating}
          onAdjustCommentCount={adjustCommentCount}
        />
      )}
    </div>
  );
}
