import type { ChapterSort, ChapterSummary } from '../api/types'

/** Source discovery order, optionally inverted for display / prev-next. */
export function orderChapters(
  chapters: ChapterSummary[],
  chapterSort: ChapterSort = 'source',
): ChapterSummary[] {
  const ordered = [...chapters].sort((a, b) => a.order_index - b.order_index)
  return chapterSort === 'reversed' ? ordered.reverse() : ordered
}
