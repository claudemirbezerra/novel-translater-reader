import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  createDiscovery,
  searchDiscoverySites,
  selectDiscoveryCandidate,
} from '../src/api/client'
import type { Discovery } from '../src/api/types'
import DiscoverPage from '../src/pages/DiscoverPage'

vi.mock('../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api/client')>()),
  createDiscovery: vi.fn(),
  selectDiscoveryCandidate: vi.fn(),
  searchDiscoverySites: vi.fn(),
}))

const create = vi.mocked(createDiscovery)
const select = vi.mocked(selectDiscoveryCandidate)
const searchSites = vi.mocked(searchDiscoverySites)

const base: Discovery = {
  id: 'd1',
  outcome: 'single',
  candidates: [],
  sites: [],
}

const RODYA = '鉄槌のロージャ ～フラレた後のファンタジー～'

async function submit(title: string) {
  const user = userEvent.setup()
  render(<DiscoverPage />)
  const input = screen.getByLabelText('Título da novel')
  if (title) await user.type(input, title)
  await user.click(screen.getByRole('button', { name: 'Descobrir' }))
  return user
}

beforeEach(() => {
  create.mockReset()
  select.mockReset()
  searchSites.mockReset()
})

describe('DiscoverPage original-name flow', () => {
  it('has no Japanese or Korean language selector', () => {
    render(<DiscoverPage />)
    expect(screen.queryByLabelText('Idioma original')).not.toBeInTheDocument()
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument()
  })

  it('does not call createDiscovery while the reader is still typing', async () => {
    const user = userEvent.setup()
    render(<DiscoverPage />)

    await user.type(screen.getByLabelText('Título da novel'), 'Rodya')

    expect(create).not.toHaveBeenCalled()
  })

  it('submits once with { title } only', async () => {
    create.mockResolvedValue({ ...base, outcome: 'unrecognized', search_error: { message: 'x' } })

    await submit('Rodya the hammer')

    expect(create).toHaveBeenCalledTimes(1)
    expect(create).toHaveBeenCalledWith({ title: 'Rodya the hammer' })
  })

  it('shows the original name and Procurar sites com novel with no site list', async () => {
    create.mockResolvedValue({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: [],
    })

    await submit('Rodya the hammer')

    expect(await screen.findByText(RODYA)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Procurar sites com novel' })).toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    expect(screen.queryByRole('list', { name: /sites/i })).not.toBeInTheDocument()
  })

  it('warns about an empty title with no sites button', async () => {
    create.mockResolvedValue({ ...base, outcome: 'empty_title' })

    await submit('')

    expect(await screen.findByRole('status')).toHaveTextContent('Digite o título')
    expect(screen.queryByRole('button', { name: 'Procurar sites com novel' })).not.toBeInTheDocument()
  })

  it('shows no_published_title notice and no sites button', async () => {
    create.mockResolvedValue({ ...base, outcome: 'no_published_title' })

    await submit('asdf')

    expect(await screen.findByRole('status')).toHaveTextContent('nome original')
    expect(screen.queryByRole('button', { name: 'Procurar sites com novel' })).not.toBeInTheDocument()
  })

  it('shows search_error instead of unrecognized copy when there are no candidates', async () => {
    create.mockResolvedValue({
      ...base,
      outcome: 'unrecognized',
      search_error: { message: 'Não foi possível buscar os sites agora. Tente de novo em instantes.' },
    })

    await submit('x')

    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível buscar')
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
    expect(screen.queryByText(/não reconhecida/i)).not.toBeInTheDocument()
  })

  it('lists ambiguous candidates without sites; selection keeps the name and enables the button', async () => {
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
      sites: [],
    })
    render(<DiscoverPage />)
    await user.type(screen.getByLabelText('Título da novel'), 'hammer')
    await user.click(screen.getByRole('button', { name: 'Descobrir' }))

    const options = await screen.findAllByRole('button', { name: /鉄槌|ハンマーの少年/ })
    expect(options).toHaveLength(2)
    expect(screen.queryByRole('button', { name: 'Procurar sites com novel' })).not.toBeInTheDocument()

    await user.click(within(screen.getByRole('list')).getByRole('button', { name: 'ハンマーの少年' }))

    expect(select).toHaveBeenCalledWith('d1', 'k2')
    expect(await screen.findByRole('button', { name: 'Procurar sites com novel' })).toBeEnabled()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('shows the API error message and no results when the request fails', async () => {
    create.mockRejectedValue(new ApiError(500, 'internal_error', 'Erro interno.'))

    await submit('x')

    expect(await screen.findByRole('alert')).toHaveTextContent('Erro interno.')
  })

  it('clears the previous name before a new submit response', async () => {
    create.mockResolvedValueOnce({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
    })
    const user = await submit('first')
    expect(await screen.findByText(RODYA)).toBeInTheDocument()

    create.mockResolvedValueOnce({ ...base, outcome: 'no_published_title' })
    await user.clear(screen.getByLabelText('Título da novel'))
    await user.type(screen.getByLabelText('Título da novel'), 'second')
    await user.click(screen.getByRole('button', { name: 'Descobrir' }))

    expect(await screen.findByRole('status')).toHaveTextContent('nome original')
    expect(screen.queryByText(RODYA)).not.toBeInTheDocument()
  })

  it('calls the sites endpoint and lists each site title and URL', async () => {
    create.mockResolvedValue({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: [],
    })
    searchSites.mockResolvedValue({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: [
        { rank: 1, title: 'Kakuyomu', url: 'https://kakuyomu.jp/works/1177354054885391346' },
        { rank: 2, title: 'Other', url: 'https://other.test/novel' },
      ],
    })
    const user = await submit('Rodya the hammer')
    await user.click(await screen.findByRole('button', { name: 'Procurar sites com novel' }))

    expect(searchSites).toHaveBeenCalledWith('d1')
    expect(await screen.findByText('Kakuyomu')).toBeInTheDocument()
    expect(screen.getByText('https://kakuyomu.jp/works/1177354054885391346')).toBeInTheDocument()
    expect(screen.getByText('Other')).toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('activates a site through onOpenSite without target=_blank', async () => {
    const onOpenSite = vi.fn()
    create.mockResolvedValue({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: [],
    })
    searchSites.mockResolvedValue({
      ...base,
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: [
        { rank: 1, title: 'Kakuyomu', url: 'https://kakuyomu.jp/works/1177354054885391346' },
      ],
    })
    const user = userEvent.setup()
    render(<DiscoverPage onOpenSite={onOpenSite} />)
    await user.type(screen.getByLabelText('Título da novel'), 'Rodya')
    await user.click(screen.getByRole('button', { name: 'Descobrir' }))
    await user.click(await screen.findByRole('button', { name: 'Procurar sites com novel' }))
    await user.click(await screen.findByRole('button', { name: /Kakuyomu/ }))

    expect(onOpenSite).toHaveBeenCalledWith('https://kakuyomu.jp/works/1177354054885391346')
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })
})
