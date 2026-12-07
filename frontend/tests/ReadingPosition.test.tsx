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

// jsdom has no layout, no scrollIntoView, and no IntersectionObserver.
let scrolled: string[]
let observers: FakeObserver[]

class FakeObserver {
  targets: Element[] = []
  callback: IntersectionObserverCallback
  constructor(callback: IntersectionObserverCallback) {
    this.callback = callback
    observers.push(this)
  }
  observe(target: Element) {
    this.targets.push(target)
  }
  unobserve() {}
  disconnect() {}
  takeRecords() {
    return []
  }
  // Report the given paragraphs as the ones in view.
  show(indexes: number[]) {
    const entries = this.targets.map((target, index) => ({
      target,
      isIntersecting: indexes.includes(index),
    })) as IntersectionObserverEntry[]
    this.callback(entries, this as unknown as IntersectionObserver)
  }
}

beforeEach(() => {
  scrolled = []
  observers = []
  Element.prototype.scrollIntoView = vi.fn(function (this: Element) {
    scrolled.push(this.textContent ?? '')
  })
  vi.stubGlobal('IntersectionObserver', FakeObserver)
  read.mockReset()
  save.mockReset()
  save.mockImplementation(async (_workId, position) => position)
})

afterEach(() => {
  vi.unstubAllGlobals()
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

  it('saves the topmost visible paragraph when the reader scrolls', async () => {
    read.mockResolvedValue(reading())
    renderReader()
    await screen.findByRole('article')
    await waitFor(() => expect(observers.length).toBeGreaterThan(0))

    observers[observers.length - 1].show([2, 3])

    await waitFor(() =>
      expect(save).toHaveBeenCalledWith('w1', { chapter_id: 'c2', paragraph_index: 2 }),
    )
  })

  it('does not save the same paragraph twice in a row', async () => {
    read.mockResolvedValue(reading())
    renderReader({ startParagraph: 2 })
    await screen.findByRole('article')
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1))

    observers[observers.length - 1].show([2, 3])
    await new Promise((resolve) => setTimeout(resolve, 600))

    expect(save).toHaveBeenCalledTimes(1)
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

  it('works where the browser has no IntersectionObserver', async () => {
    vi.stubGlobal('IntersectionObserver', undefined)
    read.mockResolvedValue(reading())
    renderReader({ startParagraph: 2 })

    await screen.findByRole('article')

    expect(scrolled).toEqual(['Dois.'])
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
    read.mockResolvedValue(reading())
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
    read.mockResolvedValue(reading({ id: 'c3', title: 'Capítulo três', order_index: 2 }))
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
    read.mockImplementation(async (_workId, chapterId) =>
      reading({ id: chapterId, title: chapterId === 'c3' ? 'Capítulo três' : 'Capítulo dois' }),
    )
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
