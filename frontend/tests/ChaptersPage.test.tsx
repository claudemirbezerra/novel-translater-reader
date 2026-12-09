import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  getWork,
  listWorks,
  openWork,
  readChapter,
  requestChapter,
} from '../src/api/client'
import type { ChapterReading, ChapterRequestResult, Work, WorkSummary } from '../src/api/types'
import ChaptersPage from '../src/pages/ChaptersPage'

vi.mock('../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api/client')>()),
  listWorks: vi.fn(),
  openWork: vi.fn(),
  getWork: vi.fn(),
  readChapter: vi.fn(),
  requestChapter: vi.fn(),
  savePosition: vi.fn().mockResolvedValue(undefined),
}))

vi.mock('../src/api/positionQueue', () => ({
  voidPositionSave: vi.fn().mockResolvedValue(null),
}))

const list = vi.mocked(listWorks)
const open = vi.mocked(openWork)
const get = vi.mocked(getWork)
const read = vi.mocked(readChapter)
const request = vi.mocked(requestChapter)

const URL_A = 'https://novels.test/series/rodya-the-hammer'
const URL_B = 'https://novels.test/series/other'

const shelf: WorkSummary[] = [
  { id: 'w1', source_url: URL_A },
  { id: 'w2', source_url: URL_B },
]

function work(overrides: Partial<Work> = {}): Work {
  return {
    id: 'w1',
    source_url: URL_A,
    already_existed: false,
    chapters: [
      { id: 'c2', title: 'Capítulo dois', order_index: 1 },
      { id: 'c1', title: 'Capítulo um', order_index: 0 },
      { id: 'c3', title: 'Capítulo três', order_index: 2 },
    ],
    ...overrides,
  }
}

async function renderPage(works: WorkSummary[] = []) {
  list.mockResolvedValue(works)
  const user = userEvent.setup()
  render(<ChaptersPage />)
  await waitFor(() => expect(list).toHaveBeenCalled())
  return user
}

async function submit(user: ReturnType<typeof userEvent.setup>, url: string) {
  await user.type(screen.getByLabelText('Endereço da novel'), url)
  await user.click(screen.getByRole('button', { name: 'Abrir' }))
}

function reading(overrides: Partial<ChapterReading> = {}): ChapterReading {
  return {
    id: 'c1',
    work_id: 'w1',
    title: 'Capítulo um',
    order_index: 0,
    paragraphs: ['Ródjia entrou na forja.'],
    served_from_cache: false,
    source_was_portuguese: false,
    prompt_version: 'literary_pt_v1',
    ...overrides,
  }
}

beforeEach(() => {
  list.mockReset()
  open.mockReset()
  get.mockReset()
  read.mockReset()
  request.mockReset()
})

describe('discovery handoff', () => {
  it('opens initialSourceUrl with openWork and reuses an existing work', async () => {
    list.mockResolvedValue(shelf)
    open.mockResolvedValue(work({ already_existed: true }))
    render(<ChaptersPage initialSourceUrl={URL_A} />)

    await waitFor(() => expect(open).toHaveBeenCalledWith(URL_A))
    expect(await screen.findByRole('status')).toHaveTextContent('já estava na prateleira')
    expect(open).toHaveBeenCalledTimes(1)
  })
})

describe('incomplete chapter list', () => {
  it('shows a notice when chapters_incomplete is true', async () => {
    const user = await renderPage()
    open.mockResolvedValue(work({ chapters_incomplete: true }))
    await submit(user, URL_A)

    expect(await screen.findByRole('status')).toHaveTextContent('pode estar incompleta')
    expect(screen.getByRole('button', { name: 'Capítulo um' })).toBeInTheDocument()
  })
})

describe('shelf', () => {
  it('lists the works already opened', async () => {
    await renderPage(shelf)

    const items = await screen.findAllByRole('button', { name: /novels\.test/ })
    expect(items.map((el) => el.textContent)).toEqual([URL_A, URL_B])
  })

  it('says the shelf is empty when no work was opened', async () => {
    await renderPage([])

    expect(await screen.findByText(/nenhuma obra/i)).toBeInTheDocument()
  })

  it('shows an error, not an empty shelf, when the shelf cannot be loaded', async () => {
    list.mockRejectedValue(new ApiError(0, 'network_error', 'Não foi possível falar com o servidor.'))
    render(<ChaptersPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível falar')
    expect(screen.queryByText(/nenhuma obra/i)).not.toBeInTheDocument()
  })

  it('opens a work of the shelf and lists its chapters in order_index order', async () => {
    const user = await renderPage(shelf)
    get.mockResolvedValue(work())

    await user.click(await screen.findByRole('button', { name: URL_A }))

    expect(get).toHaveBeenCalledWith('w1')
    const chapters = await screen.findByRole('list', { name: 'Capítulos da obra' })
    expect(within(chapters).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Capítulo um',
      'Capítulo dois',
      'Capítulo três',
    ])
  })

  it('reverses the chapter list when chapterSort is reversed and reports the change', async () => {
    const onChapterSortChange = vi.fn()
    list.mockResolvedValue(shelf)
    get.mockResolvedValue(work())
    const user = userEvent.setup()
    const { rerender } = render(
      <ChaptersPage
        chapterSort="source"
        onChapterSortChange={onChapterSortChange}
      />,
    )
    await waitFor(() => expect(list).toHaveBeenCalled())
    await user.click(await screen.findByRole('button', { name: URL_A }))
    await screen.findByRole('list', { name: 'Capítulos da obra' })

    await user.selectOptions(screen.getByLabelText(/ordem da lista/i), 'reversed')
    expect(onChapterSortChange).toHaveBeenCalledWith('reversed')

    rerender(
      <ChaptersPage
        chapterSort="reversed"
        onChapterSortChange={onChapterSortChange}
      />,
    )
    const chapters = screen.getByRole('list', { name: 'Capítulos da obra' })
    expect(within(chapters).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Capítulo três',
      'Capítulo dois',
      'Capítulo um',
    ])
  })

  it('shows an error when a work of the shelf cannot be loaded', async () => {
    const user = await renderPage(shelf)
    get.mockRejectedValue(new ApiError(404, 'not_found', 'Obra não encontrada.'))

    await user.click(await screen.findByRole('button', { name: URL_A }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Obra não encontrada.')
    expect(screen.queryByRole('list', { name: 'Capítulos da obra' })).not.toBeInTheDocument()
  })
})

describe('opening an address', () => {
  it('sends the address and shows the chapters in the order received', async () => {
    const user = await renderPage([])
    open.mockResolvedValue(work())

    await submit(user, URL_A)

    expect(open).toHaveBeenCalledWith(URL_A)
    const chapters = await screen.findByRole('list', { name: 'Capítulos da obra' })
    expect(within(chapters).getAllByRole('listitem')).toHaveLength(3)
    expect(within(chapters).getAllByRole('listitem')[0]).toHaveTextContent('Capítulo um')
  })

  it('puts the new work on the shelf', async () => {
    const user = await renderPage([])
    open.mockResolvedValue(work())

    await submit(user, URL_A)

    expect(await screen.findByRole('button', { name: URL_A })).toBeInTheDocument()
    expect(screen.queryByText(/nenhuma obra/i)).not.toBeInTheDocument()
  })

  it('does not duplicate a work that already existed, and says so', async () => {
    const user = await renderPage(shelf)
    open.mockResolvedValue(work({ already_existed: true }))
    await screen.findByRole('button', { name: URL_A })

    await submit(user, URL_A)

    expect(await screen.findByRole('status')).toHaveTextContent(/já estava/i)
    expect(screen.getAllByRole('button', { name: URL_A })).toHaveLength(1)
    expect(screen.getByRole('list', { name: 'Capítulos da obra' })).toBeInTheDocument()
  })

  it('offers no chapter links to the reader or to any host', async () => {
    const user = await renderPage([])
    open.mockResolvedValue(work())

    await submit(user, URL_A)

    await screen.findByRole('list', { name: 'Capítulos da obra' })
    expect(screen.queryAllByRole('link')).toHaveLength(0)
  })

  it.each([
    ['invalid_url', 422, 'O endereço não é válido.'],
    ['no_chapters', 422, 'A página não lista capítulos.'],
    ['unreachable', 502, 'A página não respondeu.'],
  ] as const)('shows the %s error with no chapters and no new work', async (code, status, message) => {
    const user = await renderPage(shelf)
    open.mockRejectedValue(new ApiError(status, code, message))
    await screen.findByRole('button', { name: URL_A })

    await submit(user, 'https://novels.test/nothing')

    expect(await screen.findByRole('alert')).toHaveTextContent(message)
    expect(screen.queryByRole('list', { name: 'Capítulos da obra' })).not.toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: /novels\.test\/series/ })).toHaveLength(2)
  })

  it('does not ask the backend for an empty address and says why', async () => {
    const user = await renderPage([])

    await user.click(screen.getByRole('button', { name: 'Abrir' }))

    expect(open).not.toHaveBeenCalled()
    expect(await screen.findByRole('alert')).toHaveTextContent(/endereço/i)
  })

  it('disables the button while the page is being read', async () => {
    const user = await renderPage([])
    let finish: (w: Work) => void = () => {}
    open.mockReturnValue(new Promise<Work>((resolve) => (finish = resolve)))

    await submit(user, URL_A)

    expect(screen.getByRole('button', { name: /abrindo/i })).toBeDisabled()
    finish(work())
    expect(await screen.findByRole('button', { name: 'Abrir' })).toBeEnabled()
  })

  it('clears the previous chapters when the next address fails', async () => {
    const user = await renderPage([])
    open.mockResolvedValueOnce(work())
    await submit(user, URL_A)
    await screen.findByRole('list', { name: 'Capítulos da obra' })

    open.mockRejectedValueOnce(new ApiError(422, 'no_chapters', 'A página não lista capítulos.'))
    await user.clear(screen.getByLabelText('Endereço da novel'))
    await submit(user, 'https://novels.test/empty')

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Capítulos da obra' })).not.toBeInTheDocument()
  })
})

describe('opening a chapter to read', () => {
  it('opens the reader from a chapter button and returns to the list', async () => {
    const user = await renderPage([])
    open.mockResolvedValue(work())
    read.mockResolvedValue(reading())
    await submit(user, URL_A)
    await screen.findByRole('list', { name: 'Capítulos da obra' })

    await user.click(screen.getByRole('button', { name: 'Capítulo um' }))

    expect(read).toHaveBeenCalledWith('w1', 'c1', expect.any(AbortSignal))
    expect(await screen.findByText('Ródjia entrou na forja.')).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Capítulos da obra' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /voltar à lista/i }))

    expect(await screen.findByRole('list', { name: 'Capítulos da obra' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Capítulo um' })).toBeInTheDocument()
  })

  it('moves to the next and previous chapter from the reader', async () => {
    const user = await renderPage([])
    open.mockResolvedValue(work())
    // Resolve by chapter id so StrictMode's double mount does not burn a Once queue.
    read.mockImplementation(async (_workId, chapterId) => {
      const titles: Record<string, { title: string; order_index: number }> = {
        c2: { title: 'Capítulo dois', order_index: 1 },
        c3: { title: 'Capítulo três', order_index: 2 },
      }
      const meta = titles[chapterId] ?? { title: 'Capítulo um', order_index: 0 }
      return reading({ id: chapterId, ...meta })
    })
    await submit(user, URL_A)
    await screen.findByRole('list', { name: 'Capítulos da obra' })

    await user.click(screen.getByRole('button', { name: 'Capítulo dois' }))
    expect(await screen.findByRole('heading', { name: 'Capítulo dois' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /próximo/i }))
    expect(await screen.findByRole('heading', { name: 'Capítulo três' })).toBeInTheDocument()
    expect(read).toHaveBeenLastCalledWith('w1', 'c3', expect.any(AbortSignal))

    await user.click(screen.getByRole('button', { name: /anterior/i }))
    expect(await screen.findByRole('heading', { name: 'Capítulo dois' })).toBeInTheDocument()
    expect(read).toHaveBeenLastCalledWith('w1', 'c2', expect.any(AbortSignal))
  })
})

describe('translated titles (US1)', () => {
  it('shows the work Portuguese name and chapter title_pt on the listing', async () => {
    const user = await renderPage([])
    open.mockResolvedValue(
      work({
        source_title: 'ロディヤ・ザ・ハンマー',
        title_pt: 'Ródjia, o Martelo',
        chapters: [
          { id: 'c1', title: '第1話', title_pt: 'Capítulo 1', order_index: 0 },
          { id: 'c2', title: '第2話', title_pt: 'Capítulo 2', order_index: 1 },
        ],
      }),
    )

    await submit(user, URL_A)

    expect(await screen.findByRole('heading', { name: 'Ródjia, o Martelo' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ródjia, o Martelo' })).toBeInTheDocument()
    const chapters = screen.getByRole('list', { name: 'Capítulos da obra' })
    expect(within(chapters).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Capítulo 1',
      'Capítulo 2',
    ])
  })

  it('falls back to source title then URL when title_pt is missing', async () => {
    const user = await renderPage([])
    open.mockResolvedValue(
      work({
        source_title: 'Rodya the Hammer',
        title_pt: null,
        chapters: [{ id: 'c1', title: 'Chapter 1', title_pt: null, order_index: 0 }],
      }),
    )

    await submit(user, URL_A)

    expect(await screen.findByRole('heading', { name: 'Rodya the Hammer' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Chapter 1' })).toBeInTheDocument()
  })

  it('uses title_pt on the resume label', async () => {
    const user = await renderPage([])
    open.mockResolvedValue(
      work({
        title_pt: 'Ródjia, o Martelo',
        position: { chapter_id: 'c1', paragraph_index: 2 },
        chapters: [
          { id: 'c1', title: '第1話', title_pt: 'Capítulo 1', order_index: 0 },
          { id: 'c2', title: '第2話', title_pt: 'Capítulo 2', order_index: 1 },
        ],
      }),
    )

    await submit(user, URL_A)

    expect(await screen.findByRole('button', { name: /Continuar leitura: Capítulo 1/ })).toBeInTheDocument()
  })
})

describe('chapter request field (US4)', () => {
  async function openThenField(user: ReturnType<typeof userEvent.setup>) {
    open.mockResolvedValue(work())
    await submit(user, URL_A)
    await screen.findByRole('list', { name: 'Capítulos da obra' })
  }

  function chapterField() {
    return screen.getByRole('textbox', { name: 'Capítulo' })
  }

  it('shows the chapter field on an open work', async () => {
    const user = await renderPage([])
    await openThenField(user)

    expect(chapterField()).toBeInTheDocument()
  })

  it('shows the chapter field after no_chapters for the address just submitted', async () => {
    const user = await renderPage([])
    open.mockRejectedValue(
      new ApiError(422, 'no_chapters', 'Essa página não apresenta uma lista de capítulos.'),
    )
    await submit(user, URL_A)

    expect(await screen.findByRole('alert')).toHaveTextContent(/não apresenta/i)
    expect(chapterField()).toBeInTheDocument()
  })

  it('does not call the API on empty submit', async () => {
    const user = await renderPage([])
    await openThenField(user)

    await user.click(screen.getByRole('button', { name: /pedir capítulo/i }))

    expect(request).not.toHaveBeenCalled()
  })

  it('one match renders a button and does not open the reader by itself', async () => {
    const user = await renderPage([])
    await openThenField(user)
    request.mockResolvedValue({
      matches: [{ id: 'c1', title: '第12話', title_pt: 'Capítulo 12', order_index: 11 }],
    } satisfies ChapterRequestResult)

    await user.type(chapterField(), '12')
    await user.click(screen.getByRole('button', { name: /pedir capítulo/i }))

    expect(request).toHaveBeenCalledWith({ query: '12', work_id: 'w1' })
    expect(
      await screen.findByRole('button', { name: 'Capítulo 12' }),
    ).toBeInTheDocument()
    expect(read).not.toHaveBeenCalled()
    expect(screen.queryByText('Ródjia entrou na forja.')).not.toBeInTheDocument()
  })

  it('several matches render a choice', async () => {
    const user = await renderPage([])
    await openThenField(user)
    request.mockResolvedValue({
      matches: [
        { id: 'c12', title: '第12話', order_index: 0 },
        { id: 'c11', title: '第11話', order_index: 11 },
      ],
    })

    await user.type(chapterField(), '12')
    await user.click(screen.getByRole('button', { name: /pedir capítulo/i }))

    const choices = await screen.findByRole('list', { name: /escolha/i })
    expect(within(choices).getAllByRole('button')).toHaveLength(2)
    expect(read).not.toHaveBeenCalled()
  })

  it('zero matches show message', async () => {
    const user = await renderPage([])
    await openThenField(user)
    request.mockResolvedValue({
      matches: [],
      message: 'Esse capítulo não está nesta página.',
    })

    await user.type(chapterField(), '999')
    await user.click(screen.getByRole('button', { name: /pedir capítulo/i }))

    expect(await screen.findByText(/não está nesta página/i)).toBeInTheDocument()
  })

  it('open work sends work_id', async () => {
    const user = await renderPage([])
    await openThenField(user)
    request.mockResolvedValue({ matches: [], message: 'Esse capítulo não está nesta página.' })

    await user.type(chapterField(), '3')
    await user.click(screen.getByRole('button', { name: /pedir capítulo/i }))

    expect(request).toHaveBeenCalledWith({ query: '3', work_id: 'w1' })
  })

  it('the no-chapters case sends source_url', async () => {
    const user = await renderPage([])
    open.mockRejectedValue(
      new ApiError(422, 'no_chapters', 'Essa página não apresenta uma lista de capítulos.'),
    )
    await submit(user, URL_A)
    await screen.findByRole('textbox', { name: 'Capítulo' })
    request.mockResolvedValue({
      matches: [],
      message: 'Esse capítulo não está nesta página.',
    })

    await user.type(chapterField(), '12')
    await user.click(screen.getByRole('button', { name: /pedir capítulo/i }))

    expect(request).toHaveBeenCalledWith({ query: '12', source_url: URL_A })
  })

  it('choosing a match opens the existing reader', async () => {
    const user = await renderPage([])
    await openThenField(user)
    request.mockResolvedValue({
      matches: [{ id: 'c1', title: '第12話', title_pt: 'Capítulo 12', order_index: 0 }],
    })
    read.mockResolvedValue(reading({ title: 'Capítulo 12' }))

    await user.type(chapterField(), '12')
    await user.click(screen.getByRole('button', { name: /pedir capítulo/i }))
    const offered = await screen.findByRole('button', { name: 'Capítulo 12' })
    // Prefer the match list button over the shelf chapter list entry with the same name.
    await user.click(offered)

    expect(read).toHaveBeenCalledWith('w1', 'c1', expect.any(AbortSignal))
    expect(await screen.findByText('Ródjia entrou na forja.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /voltar à lista/i })).toBeInTheDocument()
  })
})

describe('shelf races and stale errors', () => {
  it('keeps a work opened while the first shelf request is still pending', async () => {
    let finish: (works: WorkSummary[]) => void = () => {}
    list.mockReturnValue(new Promise<WorkSummary[]>((resolve) => (finish = resolve)))
    open.mockResolvedValue(work({ id: 'w9', source_url: URL_A }))
    const user = userEvent.setup()
    render(<ChaptersPage />)

    await submit(user, URL_A)
    await screen.findByRole('list', { name: 'Capítulos da obra' })
    finish([{ id: 'w2', source_url: URL_B }])

    expect(await screen.findByRole('button', { name: URL_B })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: URL_A })).toBeInTheDocument()
  })

  it('still lists a work opened after the shelf failed to load, and keeps the warning', async () => {
    list.mockRejectedValue(new ApiError(0, 'network_error', 'Não foi possível falar com o servidor.'))
    open.mockResolvedValue(work({ id: 'w9', source_url: URL_A }))
    const user = userEvent.setup()
    render(<ChaptersPage />)
    await screen.findByRole('alert')

    await submit(user, URL_A)

    expect(await screen.findByRole('button', { name: URL_A })).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Não foi possível falar')
    expect(screen.queryByText(/nenhuma obra/i)).not.toBeInTheDocument()
  })
})