import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, getWork, listWorks, readChapter, savePosition } from '../src/api/client'
import type { ChapterReading, ChapterSummary, Position, Work, WorkSummary } from '../src/api/types'
import ChaptersPage from '../src/pages/ChaptersPage'
import ReaderPage from '../src/pages/ReaderPage'

vi.mock('../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api/client')>()),
  listWorks: vi.fn(),
  getWork: vi.fn(),
  readChapter: vi.fn(),
  savePosition: vi.fn(),
}))

// Keep the same in-order queue as production so late answers cannot leapfrog.
const positionTails = new Map<string, Promise<unknown>>()
vi.mock('../src/api/positionQueue', () => ({
  voidPositionSave: vi.fn((workId: string, position: Position) => {
    const run = (positionTails.get(workId) ?? Promise.resolve()).then(async () => {
      try {
        return (await savePosition(workId, position)) ?? position
      } catch {
        return null
      }
    })
    positionTails.set(workId, run)
    return run
  }),
}))

const list = vi.mocked(listWorks)
const get = vi.mocked(getWork)
const read = vi.mocked(readChapter)
const save = vi.mocked(savePosition)

const URL_A = 'https://novels.test/series/rodya-the-hammer'
const URL_B = 'https://novels.test/series/other'

const chapters: ChapterSummary[] = [
  { id: 'c1', title: 'Capítulo um', order_index: 0 },
  { id: 'c2', title: 'Capítulo dois', order_index: 1 },
  { id: 'c3', title: 'Capítulo três', order_index: 2 },
]

const PARAGRAPHS = ['Zero.', 'Um.', 'Dois.', 'Três.', 'Quatro.']

function reading(overrides: Partial<ChapterReading> = {}): ChapterReading {
  return {
    id: 'c2',
    work_id: 'w1',
    title: 'Capítulo dois',
    order_index: 1,
    paragraphs: PARAGRAPHS,
    served_from_cache: true,
    source_was_portuguese: false,
    prompt_version: 'literary_pt_v1',
    ...overrides,
  }
}

// jsdom has no layout and no scrollIntoView. The reader measures its paragraphs with
// getBoundingClientRect on scroll, so a test says where each paragraph sits.
let scrolled: string[]
let tops: number[]

function scrollTo(firstTops: number[]) {
  tops = firstTops
  window.dispatchEvent(new Event('scroll'))
}

beforeEach(() => {
  scrolled = []
  tops = []
  Element.prototype.scrollIntoView = vi.fn(function (this: Element) {
    scrolled.push(this.textContent ?? '')
  })
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (
    this: Element,
  ) {
    const index = PARAGRAPHS.indexOf(this.textContent ?? '')
    const top = index >= 0 && tops[index] !== undefined ? tops[index] : index * 100
    return { top, bottom: top + 80, left: 0, right: 0, width: 0, height: 80, x: 0, y: top } as DOMRect
  })
  read.mockReset()
  save.mockReset()
  save.mockImplementation(async (_workId, position) => position)
  positionTails.clear()
})

afterEach(() => {
  vi.restoreAllMocks()
})
function renderReader(
  props: {
    chapterId?: string
    startParagraph?: number
    onPositionSaved?: (position: Position) => void
  } = {},
) {
  return render(
    <ReaderPage
      workId="w1"
      chapterId={props.chapterId ?? 'c2'}
      chapters={chapters}
      startParagraph={props.startParagraph}
      onPositionSaved={props.onPositionSaved}
      onBack={() => {}}
      onNavigate={() => {}}
    />,
  )
}

describe('ReaderPage restores and saves the reading point', () => {
  it('opens the chapter at the saved paragraph', async () => {
    read.mockResolvedValue(reading())
    renderReader({ startParagraph: 3 })

    await screen.findByRole('article')

    expect(scrolled).toEqual(['Três.'])
  })

  it('does not scroll when the chapter opens at its start', async () => {
    read.mockResolvedValue(reading())
    renderReader({ startParagraph: 0 })

    await screen.findByRole('article')

    expect(scrolled).toEqual([])
  })

  it('stops at the last paragraph when the saved one is past the end', async () => {
    read.mockResolvedValue(reading())
    renderReader({ startParagraph: 40 })

    await screen.findByRole('article')

    expect(scrolled).toEqual(['Quatro.'])
  })

  it('saves where the reader is as soon as the chapter shows', async () => {
    read.mockResolvedValue(reading())
    renderReader({ startParagraph: 3 })

    await screen.findByRole('article')

    await waitFor(() =>
      expect(save).toHaveBeenCalledWith('w1', { chapter_id: 'c2', paragraph_index: 3 }),
    )
  })

  it('saves paragraph 0 for a chapter opened with no saved point', async () => {
    read.mockResolvedValue(reading())
    renderReader()

    await screen.findByRole('article')

    await waitFor(() =>
      expect(save).toHaveBeenCalledWith('w1', { chapter_id: 'c2', paragraph_index: 0 }),
    )
  })

  it('saves the first paragraph that starts on screen when the reader scrolls', async () => {
    read.mockResolvedValue(reading())
    renderReader()
    await screen.findByRole('article')

    scrollTo([-300, -200, 10, 110, 210])

    await waitFor(() =>
      expect(save).toHaveBeenCalledWith('w1', { chapter_id: 'c2', paragraph_index: 2 }),
    )
  })

  it('follows an upward scroll too, when no paragraph enters or leaves the screen', async () => {
    read.mockResolvedValue(reading())
    renderReader({ startParagraph: 3 })
    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1))

    scrollTo([-50, 40, 140, 240, 340])

    await waitFor(() =>
      expect(save).toHaveBeenLastCalledWith('w1', { chapter_id: 'c2', paragraph_index: 1 }),
    )
  })

  it('keeps a paragraph that fills the screen as the reading point', async () => {
    read.mockResolvedValue(reading())
    renderReader()
    await screen.findByRole('article')
    vi.mocked(Element.prototype.getBoundingClientRect).mockImplementation(function (
      this: Element,
    ) {
      const index = PARAGRAPHS.indexOf(this.textContent ?? '')
      const top = index === 0 ? -5000 : index === 1 ? -400 : 5000
      return { top, bottom: top + (index === 1 ? 2000 : 80) } as DOMRect
    })

    window.dispatchEvent(new Event('scroll'))

    await waitFor(() =>
      expect(save).toHaveBeenCalledWith('w1', { chapter_id: 'c2', paragraph_index: 1 }),
    )
  })

  it('does not save the same paragraph twice in a row', async () => {
    read.mockResolvedValue(reading())
    renderReader({ startParagraph: 2 })
    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1))

    scrollTo([-200, -100, 0, 100, 200])
    await new Promise((resolve) => setTimeout(resolve, 600))

    expect(save).toHaveBeenCalledTimes(1)
  })

  it('saves the last point at once when the reader leaves right after scrolling', async () => {
    read.mockResolvedValue(reading())
    const { unmount } = renderReader()
    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1))

    scrollTo([-300, -200, -100, 10, 110])
    unmount()

    await waitFor(() =>
      expect(save).toHaveBeenLastCalledWith('w1', { chapter_id: 'c2', paragraph_index: 3 }),
    )
  })

  it('stops listening to the scroll after the reader leaves', async () => {
    read.mockResolvedValue(reading())
    const { unmount } = renderReader()
    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1))
    unmount()
    save.mockClear()

    scrollTo([-300, -200, -100, 10, 110])
    await new Promise((resolve) => setTimeout(resolve, 500))

    expect(save).not.toHaveBeenCalled()
  })
  it('tells the parent which position was saved', async () => {
    read.mockResolvedValue(reading())
    const onPositionSaved = vi.fn()
    renderReader({ startParagraph: 1, onPositionSaved })
    await screen.findByRole('article')

    await waitFor(() =>
      expect(onPositionSaved).toHaveBeenCalledWith({ chapter_id: 'c2', paragraph_index: 1 }),
    )
  })

  it('keeps showing the chapter when saving the position fails', async () => {
    read.mockResolvedValue(reading())
    save.mockRejectedValue(new ApiError(500, 'internal_error', 'Erro interno.'))
    renderReader({ startParagraph: 1 })

    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalled())

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.getByText('Dois.')).toBeInTheDocument()
  })

  it('does not save the chapter the reader is moving to before it has loaded', async () => {
    read.mockImplementation(async (_workId, chapterId) => {
      if (chapterId === 'c3') throw new ApiError(502, 'unreachable', 'Falhou.')
      return reading()
    })
    const view = renderReader({ startParagraph: 1 })
    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1))
    save.mockClear()

    view.rerender(
      <ReaderPage
        workId="w1"
        chapterId="c3"
        chapters={chapters}
        startParagraph={0}
        onBack={() => {}}
        onNavigate={() => {}}
      />,
    )

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(save).not.toHaveBeenCalledWith('w1', expect.objectContaining({ chapter_id: 'c3' }))
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })

  it('applies the saves in the order they were made, even when an older one answers late', async () => {
    read.mockResolvedValue(reading())
    const answers: ((position: Position) => void)[] = []
    save.mockImplementation(
      (_workId, position) =>
        new Promise<Position>((resolve) => {
          answers.push(() => resolve(position))
        }),
    )
    const onPositionSaved = vi.fn()
    renderReader({ startParagraph: 1, onPositionSaved })
    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1))

    scrollTo([-300, -200, -100, 10, 110])
    await new Promise((resolve) => setTimeout(resolve, 500))

    // The second save waits for the first: the server never sees them out of order.
    expect(save).toHaveBeenCalledTimes(1)
    answers[0]({ chapter_id: 'c2', paragraph_index: 1 })
    await waitFor(() => expect(save).toHaveBeenCalledTimes(2))
    answers[1]({ chapter_id: 'c2', paragraph_index: 3 })
    await waitFor(() => expect(onPositionSaved).toHaveBeenCalledTimes(2))

    expect(save.mock.calls.map((call) => call[1].paragraph_index)).toEqual([1, 3])
    expect(onPositionSaved.mock.calls.map((call) => call[0].paragraph_index)).toEqual([1, 3])
  })

  it('keeps the saves of one work in order across a remount of the reader', async () => {
    read.mockResolvedValue(reading())
    const answers: (() => void)[] = []
    save.mockImplementation(
      (_workId, position) =>
        new Promise<Position>((resolve) => {
          answers.push(() => resolve(position))
        }),
    )
    const first = renderReader({ startParagraph: 1 })
    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1))
    first.unmount()

    renderReader({ startParagraph: 4 })
    await screen.findByRole('article')
    await new Promise((resolve) => setTimeout(resolve, 100))

    expect(save).toHaveBeenCalledTimes(1)
    answers[0]()
    await waitFor(() => expect(save).toHaveBeenCalledTimes(2))
    expect(save.mock.calls[1][1].paragraph_index).toBe(4)
    answers[1]()
  })
  it('does not save a position for a chapter that failed to load', async () => {
    read.mockRejectedValue(new ApiError(422, 'chapter_empty', 'Este capítulo não tem texto legível.'))
    renderReader({ startParagraph: 2 })

    expect(await screen.findByRole('alert')).toBeInTheDocument()

    expect(save).not.toHaveBeenCalled()
  })
})

describe('Capítulos resumes a work', () => {
  const shelf: WorkSummary[] = [
    { id: 'w1', source_url: URL_A, position: { chapter_id: 'c2', paragraph_index: 3 } },
    { id: 'w2', source_url: URL_B, position: { chapter_id: 'x1', paragraph_index: 0 } },
  ]

  function work(overrides: Partial<Work> = {}): Work {
    return {
      id: 'w1',
      source_url: URL_A,
      already_existed: true,
      chapters,
      position: { chapter_id: 'c2', paragraph_index: 3 },
      ...overrides,
    }
  }

  async function openShelfWork() {
    list.mockResolvedValue(shelf)
    get.mockResolvedValue(work())
    // The server answers with the chapter that was asked for.
    read.mockImplementation(async (_workId, chapterId) =>
      reading({ id: chapterId, title: chapters.find((c) => c.id === chapterId)?.title ?? chapterId }),
    )
    const user = userEvent.setup()
    render(<ChaptersPage />)
    await user.click(await screen.findByRole('button', { name: URL_A }))
    return user
  }

  beforeEach(() => {
    list.mockReset()
    get.mockReset()
  })

  it('shows each shelf work with its own reading point', async () => {
    list.mockResolvedValue(shelf)
    render(<ChaptersPage />)

    const items = await screen.findAllByRole('listitem')

    expect(within(items[0]).getByText(/parágrafo 4/i)).toBeInTheDocument()
    expect(within(items[1]).getByText(/parágrafo 1/i)).toBeInTheDocument()
  })

  it('shows no reading point for a work that was never read', async () => {
    list.mockResolvedValue([{ id: 'w1', source_url: URL_A, position: null }])
    render(<ChaptersPage />)

    const item = await screen.findByRole('listitem')

    expect(within(item).queryByText(/parágrafo/i)).not.toBeInTheDocument()
  })

  it('offers to continue from the saved chapter and paragraph', async () => {
    const user = await openShelfWork()

    await user.click(await screen.findByRole('button', { name: /continuar leitura/i }))

    await waitFor(() => expect(read).toHaveBeenCalledWith('w1', 'c2', expect.any(AbortSignal)))
    await screen.findByRole('article')
    expect(scrolled).toEqual(['Três.'])
  })

  it('names the chapter the reader stopped at', async () => {
    await openShelfWork()

    expect(await screen.findByRole('button', { name: /continuar leitura/i })).toHaveTextContent(
      'Capítulo dois',
    )
  })

  it('does not offer to continue a work with no saved point', async () => {
    list.mockResolvedValue([{ id: 'w1', source_url: URL_A, position: null }])
    get.mockResolvedValue(work({ position: null }))
    const user = userEvent.setup()
    render(<ChaptersPage />)
    await user.click(await screen.findByRole('button', { name: URL_A }))
    await screen.findByRole('list', { name: 'Capítulos da obra' })

    expect(screen.queryByRole('button', { name: /continuar leitura/i })).not.toBeInTheDocument()
  })

  it('reopens the saved chapter at its paragraph when picked from the list', async () => {
    const user = await openShelfWork()
    const items = await screen.findByRole('list', { name: 'Capítulos da obra' })

    await user.click(within(items).getByRole('button', { name: 'Capítulo dois' }))

    await screen.findByRole('article')
    expect(scrolled).toEqual(['Três.'])
  })

  it('opens another chapter from its start', async () => {
    const user = await openShelfWork()
    const items = await screen.findByRole('list', { name: 'Capítulos da obra' })

    await user.click(within(items).getByRole('button', { name: 'Capítulo três' }))

    await screen.findByRole('article')
    expect(scrolled).toEqual([])
    await waitFor(() =>
      expect(save).toHaveBeenCalledWith('w1', { chapter_id: 'c3', paragraph_index: 0 }),
    )
  })

  it('continues from the chapter the reader moved to, not the one first saved', async () => {
    const user = await openShelfWork()
    await user.click(await screen.findByRole('button', { name: /continuar leitura/i }))
    await screen.findByRole('article')

    await user.click(screen.getByRole('button', { name: /próximo/i }))
    await waitFor(() =>
      expect(save).toHaveBeenCalledWith('w1', { chapter_id: 'c3', paragraph_index: 0 }),
    )
    await user.click(screen.getByRole('button', { name: /voltar à lista/i }))

    expect(await screen.findByRole('button', { name: /continuar leitura/i })).toHaveTextContent(
      'Capítulo três',
    )
  })

  it('does not offer to continue when the saved chapter is gone from the list', async () => {
    list.mockResolvedValue(shelf)
    get.mockResolvedValue(work({ position: { chapter_id: 'gone', paragraph_index: 1 } }))
    const user = userEvent.setup()
    render(<ChaptersPage />)
    await user.click(await screen.findByRole('button', { name: URL_A }))
    await screen.findByRole('list', { name: 'Capítulos da obra' })

    expect(screen.queryByRole('button', { name: /continuar leitura/i })).not.toBeInTheDocument()
  })
})
