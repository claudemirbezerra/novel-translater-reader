import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, readChapter } from '../src/api/client'
import type { ChapterReading, ChapterSummary } from '../src/api/types'
import ReaderPage from '../src/pages/ReaderPage'

const chapters: ChapterSummary[] = [
  { id: 'c1', title: 'Chapter 1', order_index: 0 },
  { id: 'c2', title: 'Chapter 2', order_index: 1 },
  { id: 'c3', title: 'Chapter 3', order_index: 2 },
]

function renderReader(
  chapterId: string,
  handlers: { onBack?: () => void; onNavigate?: (id: string) => void } = {},
) {
  return render(
    <ReaderPage
      workId="w1"
      chapterId={chapterId}
      chapters={chapters}
      onBack={handlers.onBack ?? (() => {})}
      onNavigate={handlers.onNavigate ?? (() => {})}
    />,
  )
}

vi.mock('../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api/client')>()),
  readChapter: vi.fn(),
  savePosition: vi.fn().mockResolvedValue(undefined),
}))

vi.mock('../src/api/positionQueue', () => ({
  voidPositionSave: vi.fn().mockResolvedValue(null),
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
    renderReader('c1')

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

  it('prefers chapter title_pt while loading and matches API display title', async () => {
    const titledChapters: ChapterSummary[] = [
      { id: 'c1', title: '第1話', title_pt: 'Capítulo 1', order_index: 0 },
      { id: 'c2', title: '第2話', title_pt: 'Capítulo 2', order_index: 1 },
    ]
    let finish: (value: ChapterReading) => void = () => {}
    read.mockReturnValue(new Promise<ChapterReading>((resolve) => (finish = resolve)))
    render(
      <ReaderPage
        workId="w1"
        chapterId="c1"
        chapters={titledChapters}
        onBack={() => {}}
        onNavigate={() => {}}
      />,
    )

    expect(await screen.findByRole('heading', { name: 'Capítulo 1' })).toBeInTheDocument()
    finish(reading({ title: 'Capítulo 1', title_pt: 'Capítulo 1' }))
    const article = await screen.findByRole('article')
    expect(article).toHaveAttribute('aria-label', 'Capítulo 1')
    expect(screen.getByRole('heading', { name: 'Capítulo 1' })).toBeInTheDocument()
  })

  it('shows chapter_empty without inventing paragraphs', async () => {
    read.mockRejectedValue(
      new ApiError(422, 'chapter_empty', 'Este capítulo não tem texto legível.'),
    )
    renderReader('c1')

    expect(await screen.findByRole('alert')).toHaveTextContent(/texto legível/i)
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Chapter 1' })).toBeInTheDocument()
  })

  it('updates the list title when navigating after a failed read', async () => {
    read.mockRejectedValue(
      new ApiError(502, 'unreachable', 'Não foi possível preparar a leitura deste capítulo agora.'),
    )
    const onNavigate = vi.fn()
    const user = userEvent.setup()
    const { rerender } = render(
      <ReaderPage
        workId="w1"
        chapterId="c2"
        chapters={chapters}
        onBack={() => {}}
        onNavigate={onNavigate}
      />,
    )
    expect(await screen.findByRole('heading', { name: 'Chapter 2' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /próximo/i }))
    expect(onNavigate).toHaveBeenCalledWith('c3')

    rerender(
      <ReaderPage
        workId="w1"
        chapterId="c3"
        chapters={chapters}
        onBack={() => {}}
        onNavigate={onNavigate}
      />,
    )
    expect(await screen.findByRole('heading', { name: 'Chapter 3' })).toBeInTheDocument()
  })

  it('keeps the paragraphs when a warning comes with the reading', async () => {
    read.mockResolvedValue(
      reading({ warning: 'A nova geração falhou; mantendo a leitura anterior.' }),
    )
    renderReader('c1')

    expect(await screen.findByRole('status')).toHaveTextContent(/falhou/i)
    expect(screen.getByText('Ródjia entrou na forja.')).toBeInTheDocument()
  })

  it('offers a way back to the chapter list', async () => {
    read.mockResolvedValue(reading())
    const onBack = vi.fn()
    const user = userEvent.setup()
    renderReader('c1', { onBack })
    await screen.findByRole('article')

    await user.click(screen.getByRole('button', { name: /lista|voltar/i }))

    expect(onBack).toHaveBeenCalledTimes(1)
  })

  it('navigates to the next chapter without returning to the list', async () => {
    read.mockResolvedValue(reading({ id: 'c2', title: 'Chapter 2', order_index: 1 }))
    const onNavigate = vi.fn()
    const user = userEvent.setup()
    renderReader('c2', { onNavigate })
    await screen.findByRole('article')

    await user.click(screen.getByRole('button', { name: /próximo/i }))

    expect(onNavigate).toHaveBeenCalledWith('c3')
  })

  it('offers Reprocessar and refreshes without clearing current text until success', async () => {
    read.mockResolvedValueOnce(reading())
    let finishRefresh: (value: ChapterReading) => void = () => {}
    const refreshPromise = new Promise<ChapterReading>((resolve) => {
      finishRefresh = resolve
    })
    read.mockReturnValueOnce(refreshPromise)
    const user = userEvent.setup()
    renderReader('c1')
    await screen.findByRole('article')
    expect(screen.getByText('Ródjia entrou na forja.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /^reprocessar$/i }))

    expect(read).toHaveBeenLastCalledWith('w1', 'c1', expect.any(AbortSignal), {
      refresh: true,
    })
    expect(screen.getByText('Ródjia entrou na forja.')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(/regenerando/i)
    expect(screen.getByRole('button', { name: /reprocessando/i })).toBeDisabled()

    finishRefresh(
      reading({
        paragraphs: ['Nova tradução da forja.', 'Martelo renovado.'],
        served_from_cache: false,
      }),
    )

    expect(await screen.findByText('Nova tradução da forja.')).toBeInTheDocument()
    expect(screen.queryByText('Ródjia entrou na forja.')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^reprocessar$/i })).toBeEnabled()
  })

  it('keeps prior paragraphs and shows an alert when reprocess fails hard', async () => {
    read.mockResolvedValueOnce(reading())
    read.mockRejectedValueOnce(
      new ApiError(
        502,
        'unreachable',
        'Não foi possível preparar a leitura deste capítulo agora. Tente de novo.',
      ),
    )
    const user = userEvent.setup()
    renderReader('c1')
    await screen.findByRole('article')

    await user.click(screen.getByRole('button', { name: /^reprocessar$/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/não foi possível preparar/i)
    expect(screen.getByText('Ródjia entrou na forja.')).toBeInTheDocument()
  })
})
