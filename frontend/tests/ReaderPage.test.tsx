import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, readChapter } from '../src/api/client'
import type { ChapterReading } from '../src/api/types'
import ReaderPage from '../src/pages/ReaderPage'

vi.mock('../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api/client')>()),
  readChapter: vi.fn(),
}))

const read = vi.mocked(readChapter)

function reading(overrides: Partial<ChapterReading> = {}): ChapterReading {
  return {
    id: 'c1',
    work_id: 'w1',
    title: 'Chapter 1',
    order_index: 0,
    paragraphs: [
      'Ródjia entrou na forja.',
      'O martelo ecoou uma vez contra a bigorna.',
    ],
    served_from_cache: false,
    source_was_portuguese: false,
    prompt_version: 'literary_pt_v1',
    ...overrides,
  }
}

beforeEach(() => {
  read.mockReset()
})

describe('ReaderPage', () => {
  it('loads the chapter and shows each paragraph in order', async () => {
    read.mockResolvedValue(reading())
    render(<ReaderPage workId="w1" chapterId="c1" onBack={() => {}} />)

    await waitFor(() =>
      expect(read).toHaveBeenCalledWith('w1', 'c1', expect.any(AbortSignal)),
    )
    const article = await screen.findByRole('article')
    const paragraphs = article.querySelectorAll('p')
    expect([...paragraphs].map((p) => p.textContent)).toEqual([
      'Ródjia entrou na forja.',
      'O martelo ecoou uma vez contra a bigorna.',
    ])
    expect(screen.getByRole('heading', { name: 'Chapter 1' })).toBeInTheDocument()
  })

  it('shows chapter_empty without inventing paragraphs', async () => {
    read.mockRejectedValue(
      new ApiError(422, 'chapter_empty', 'Este capítulo não tem texto legível.'),
    )
    render(<ReaderPage workId="w1" chapterId="c1" onBack={() => {}} />)

    expect(await screen.findByRole('alert')).toHaveTextContent(/texto legível/i)
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })

  it('keeps the paragraphs when a warning comes with the reading', async () => {
    read.mockResolvedValue(
      reading({ warning: 'A nova geração falhou; mantendo a leitura anterior.' }),
    )
    render(<ReaderPage workId="w1" chapterId="c1" onBack={() => {}} />)

    expect(await screen.findByRole('status')).toHaveTextContent(/falhou/i)
    expect(screen.getByText('Ródjia entrou na forja.')).toBeInTheDocument()
  })

  it('offers a way back to the chapter list', async () => {
    read.mockResolvedValue(reading())
    const onBack = vi.fn()
    const user = userEvent.setup()
    render(<ReaderPage workId="w1" chapterId="c1" onBack={onBack} />)
    await screen.findByRole('article')

    await user.click(screen.getByRole('button', { name: /lista|voltar/i }))

    expect(onBack).toHaveBeenCalledTimes(1)
  })
})
