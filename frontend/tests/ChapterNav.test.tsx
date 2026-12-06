import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import ChapterNav from '../src/components/ChapterNav'
import type { ChapterSummary } from '../src/api/types'

const chapters: ChapterSummary[] = [
  { id: 'c1', title: 'Capítulo um', order_index: 0 },
  { id: 'c2', title: 'Capítulo dois', order_index: 1 },
  { id: 'c3', title: 'Capítulo três', order_index: 2 },
]

describe('ChapterNav', () => {
  it('from a middle chapter goes previous, next, and back to the list', async () => {
    const onPrevious = vi.fn()
    const onNext = vi.fn()
    const onBackToList = vi.fn()
    const user = userEvent.setup()

    render(
      <ChapterNav
        chapters={chapters}
        currentChapterId="c2"
        onPrevious={onPrevious}
        onNext={onNext}
        onBackToList={onBackToList}
      />,
    )

    await user.click(screen.getByRole('button', { name: /anterior/i }))
    await user.click(screen.getByRole('button', { name: /próximo/i }))
    await user.click(screen.getByRole('button', { name: /lista/i }))

    expect(onPrevious).toHaveBeenCalledWith('c1')
    expect(onNext).toHaveBeenCalledWith('c3')
    expect(onBackToList).toHaveBeenCalledTimes(1)
  })

  it('on the first chapter has no previous, but list and next stay', () => {
    render(
      <ChapterNav
        chapters={chapters}
        currentChapterId="c1"
        onPrevious={() => {}}
        onNext={() => {}}
        onBackToList={() => {}}
      />,
    )

    expect(screen.queryByRole('button', { name: /anterior/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /próximo/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /lista/i })).toBeInTheDocument()
  })

  it('on the last chapter has no next, but list and previous stay', () => {
    render(
      <ChapterNav
        chapters={chapters}
        currentChapterId="c3"
        onPrevious={() => {}}
        onNext={() => {}}
        onBackToList={() => {}}
      />,
    )

    expect(screen.queryByRole('button', { name: /próximo/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /anterior/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /lista/i })).toBeInTheDocument()
  })
})
