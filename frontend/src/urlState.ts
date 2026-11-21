import type { BookmarkFilter, ReviewStatus } from './types';

export interface UrlAppState {
  categoryId: number | null;
  tag: string | null;
  query: string;
  sortBy: 'latest' | 'rating';
  reviewStatusTab: ReviewStatus;
  bookmarkFilter: BookmarkFilter;
  resourceId: number | null;
}

function parsePositiveInt(raw: string | null): number | null {
  if (!raw) return null;
  const num = Number(raw);
  return Number.isInteger(num) && num > 0 ? num : null;
}

export function parseUrlState(search = window.location.search): UrlAppState {
  const params = new URLSearchParams(search);
  const sortRaw = params.get('sort');
  const statusRaw = params.get('status');
  const bookmarkRaw = params.get('bookmark');
  const bookmarkFilter: BookmarkFilter =
    bookmarkRaw === 'all' || bookmarkRaw === 'to_read' || bookmarkRaw === 'done'
      ? bookmarkRaw
      : 'none';

  return {
    categoryId: parsePositiveInt(params.get('category')),
    tag: params.get('tag')?.trim() || null,
    query: params.get('q')?.trim() || '',
    sortBy: sortRaw === 'rating' ? 'rating' : 'latest',
    reviewStatusTab: statusRaw === 'pending_review' ? 'pending_review' : 'published',
    bookmarkFilter,
    resourceId: parsePositiveInt(params.get('resource')),
  };
}

export function buildUrlSearch(state: UrlAppState): string {
  const params = new URLSearchParams();
  if (state.categoryId !== null) params.set('category', String(state.categoryId));
  if (state.tag) params.set('tag', state.tag);
  if (state.query.trim()) params.set('q', state.query.trim());
  if (state.sortBy === 'rating') params.set('sort', 'rating');
  if (state.reviewStatusTab === 'pending_review') params.set('status', 'pending_review');
  if (state.bookmarkFilter !== 'none') params.set('bookmark', state.bookmarkFilter);
  if (state.resourceId !== null) params.set('resource', String(state.resourceId));
  const qs = params.toString();
  return qs ? `?${qs}` : '';
}

export function buildResourceShareUrl(resourceId: number): string {
  return `${window.location.origin}${window.location.pathname}?resource=${resourceId}`;
}
