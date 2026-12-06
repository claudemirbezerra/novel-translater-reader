import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, createDiscovery, selectDiscoveryCandidate } from '../src/api/client'
import type { Discovery } from '../src/api/types'
import DiscoverPage from '../src/pages/DiscoverPage'

vi.mock('../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api/client')>()),
  createDiscovery: vi.fn(),
  selectDiscoveryCandidate: vi.fn(),
}))

const create = vi.mocked(createDiscovery)
const select = vi.mocked(selectDiscoveryCandidate)

const base: Discovery = {
  id: 'd1',
  target_language: 'ja',
  outcome: 'single',
  candidates: [],
  sites: [],
}

const RODYA = 'ロディア・ザ・ハンマー'

function sites(n: number) {
  return Array.from({ length: n }, (_, i) => ({
    rank: i + 1,
    title: `Site ${i + 1}`,
    url: `https://site${i + 1}.test/novel`,
    snippet: `Trecho ${i + 1}`,
  }))
}

async function submit(title: string, language?: 'Japonês' | 'Coreano') {
  const user = userEvent.setup()
  render(<DiscoverPage />)
  const input = screen.getByLabelText('Título da novel')
  if (title) await user.type(input, title)
  if (language) await user.selectOptions(screen.getByLabelText('Idioma original'), language)
  await user.click(screen.getByRole('button', { name: 'Descobrir' }))
  return user
}

beforeEach(() => {
  create.mockReset()
  select.mockReset()
})

describe('DiscoverPage outcomes', () => {
  it('sends the typed title and the chosen language', async () => {
    create.mockResolvedValue({ ...base, outcome: 'unrecognized' })

    await submit('Rodya the hammer', 'Coreano')

    expect(create).toHaveBeenCalledWith({ title: 'Rodya the hammer', target_language: 'ko' })
  })

  it('defaults to Japanese', async () => {
    create.mockResolvedValue({ ...base, outcome: 'unrecognized' })

    await submit('x')

    expect(create).toHaveBeenCalledWith({ title: 'x', target_language: 'ja' })
  })

  it('warns about an empty title, with no title and no sites', async () => {
    create.mockResolvedValue({ ...base, outcome: 'empty_title' })

    await submit('')

    expect(create).toHaveBeenCalledWith({ title: '', target_language: 'ja' })
    expect(await screen.findByRole('status')).toHaveTextContent('Digite o título')
    expect(screen.queryByRole('list')).not.toBeInTheDocument()
  })

  it('warns that the novel was not recognized, with no sites', async () => {
    create.mockResolvedValue({ ...base, outcome: 'unrecognized' })

    await submit('asdf')

    expect(await screen.findByRole('status')).toHaveTextContent('não reconhecida')
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('warns when there is no published title in the chosen language', async () => {
    create.mockResolvedValue({ ...base, outcome: 'no_published_title' })

    await submit('Rodya the hammer', 'Coreano')

    expect(await screen.findByRole('status')).toHaveTextContent('Não há título publicado')
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('shows the original title and the sites, in rank order, as plain links', async () => {
    create.mockResolvedValue({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: sites(3),
    })

    await submit('Rodya the hammer')

    expect(await screen.findByText(RODYA)).toBeInTheDocument()
    const links = screen.getAllByRole('link')
    expect(links.map((a) => a.textContent)).toEqual(['Site 1', 'Site 2', 'Site 3'])
    expect(links[0]).toHaveAttribute('href', 'https://site1.test/novel')
    expect(links[0]).toHaveAttribute('target', '_blank')
    expect(links[0]).toHaveAttribute('rel', expect.stringContaining('noopener'))
    expect(screen.getByText('Trecho 1')).toBeInTheDocument()
  })

  it('never turns a non-web address into a link', async () => {
    create.mockResolvedValue({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: [
        { rank: 1, title: 'Bad', url: 'javascript:alert(1)' },
        { rank: 2, title: 'Good', url: 'https://good.test' },
      ],
    })

    await submit('x')

    await screen.findByText(RODYA)
    expect(screen.getAllByRole('link').map((a) => a.textContent)).toEqual(['Good'])
  })

  it('keeps the title and shows the search error when the search failed', async () => {
    create.mockResolvedValue({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      search_error: { message: 'A busca não respondeu.' },
    })

    await submit('x')

    expect(await screen.findByText(RODYA)).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('A busca não respondeu.')
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('lists ambiguous candidates without sites, then searches the one chosen', async () => {
    const user = userEvent.setup()
    create.mockResolvedValue({
      ...base,
      outcome: 'ambiguous',
      candidates: [
        { id: 'k1', original_title: RODYA },
        { id: 'k2', original_title: 'ハンマーの少年' },
      ],
    })
    select.mockResolvedValue({
      ...base,
      outcome: 'ambiguous',
      candidates: [
        { id: 'k1', original_title: RODYA },
        { id: 'k2', original_title: 'ハンマーの少年' },
      ],
      selected_candidate_id: 'k2',
      sites: sites(2),
    })
    render(<DiscoverPage />)
    await user.type(screen.getByLabelText('Título da novel'), 'hammer')
    await user.click(screen.getByRole('button', { name: 'Descobrir' }))

    const options = await screen.findAllByRole('button', { name: /ロディア|ハンマーの少年/ })
    expect(options).toHaveLength(2)
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    expect(select).not.toHaveBeenCalled()

    await user.click(within(screen.getByRole('list')).getByRole('button', { name: 'ハンマーの少年' }))

    expect(select).toHaveBeenCalledWith('d1', 'k2')
    expect((await screen.findAllByRole('link')).map((a) => a.textContent)).toEqual([
      'Site 1',
      'Site 2',
    ])
  })

  it('shows the API error message and no results when the request fails', async () => {
    create.mockRejectedValue(new ApiError(502, 'unreachable', 'Não foi possível consultar o modelo.'))

    await submit('x')

    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível consultar o modelo.')
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('replaces the previous result when a new search starts', async () => {
    const user = await (async () => {
      create.mockResolvedValueOnce({
        ...base,
        candidates: [{ id: 'k1', original_title: RODYA }],
        selected_candidate_id: 'k1',
        sites: sites(1),
      })
      return submit('first')
    })()
    expect(await screen.findByText(RODYA)).toBeInTheDocument()

    create.mockResolvedValueOnce({ ...base, outcome: 'unrecognized' })
    await user.click(screen.getByRole('button', { name: 'Descobrir' }))

    expect(await screen.findByRole('status')).toHaveTextContent('não reconhecida')
    expect(screen.queryByText(RODYA)).not.toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })
})
