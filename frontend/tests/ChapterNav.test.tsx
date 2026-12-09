import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { ChapterSummary } from '../src/api/types'
import ChapterNav from '../src/components/ChapterNav'
import { orderChapters } from '../src/lib/chapterOrder'

const chapters: ChapterSummary[] = [
  { id: 'c1', title: 'Um', order_index: 0 },
  { id: 'c2', title: 'Dois', order_index: 1 },
  { id: 'c3', title: 'Três', order_index: 2 },
]

describe('ChapterNav display order', () => {
  it('follows ascending order_index when chapters are in source order', async () => {
    const onNavigate = vi.fn()
    const user = userEvent.setup()
    render(
      <ChapterNav
        chapters={orderChapters(chapters, 'source')}
        currentChapterId="c2"
        onPrevious={onNavigate}
        onNext={onNavigate}
        onBackToList={() => {}}
      />,
    )

    await user.click(screen.getByRole('button', { name: /anterior/i }))
    expect(onNavigate).toHaveBeenCalledWith('c1')
    await user.click(screen.getByRole('button', { name: /próximo/i }))
    expect(onNavigate).toHaveBeenCalledWith('c3')
  })

  it('inverts neighbors when chapters are in reversed display order', async () => {
    const onNavigate = vi.fn()
    const user = userEvent.setup()
    render(
      <ChapterNav
        chapters={orderChapters(chapters, 'reversed')}
        currentChapterId="c2"
        onPrevious={onNavigate}
        onNext={onNavigate}
        onBackToList={() => {}}
      />,
    )

    await user.click(screen.getByRole('button', { name: /anterior/i }))
    expect(onNavigate).toHaveBeenCalledWith('c3')
    await user.click(screen.getByRole('button', { name: /próximo/i }))
    expect(onNavigate).toHaveBeenCalledWith('c1')
  })
})
