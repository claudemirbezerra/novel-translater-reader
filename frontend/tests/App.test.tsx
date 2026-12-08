import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  createDiscovery,
  listWorks,
  openWork,
  searchDiscoverySites,
} from '../src/api/client'
import App from '../src/App'

vi.mock('../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api/client')>()),
  listWorks: vi.fn(),
  createDiscovery: vi.fn(),
  searchDiscoverySites: vi.fn(),
  openWork: vi.fn(),
}))

const SITE_URL = 'https://kakuyomu.jp/works/1177354054885391346'
const RODYA = '鉄槌のロージャ ～フラレた後のファンタジー～'

beforeEach(() => {
  vi.mocked(listWorks).mockResolvedValue([])
  vi.mocked(createDiscovery).mockReset()
  vi.mocked(searchDiscoverySites).mockReset()
  vi.mocked(openWork).mockReset()
})

describe('App shell', () => {
  it('renders the title, the menu, and Descobrir novel first', () => {
    render(<App />)

    expect(screen.getByRole('heading', { level: 1, name: 'Leitor de novels' })).toBeInTheDocument()
    expect(screen.getByRole('navigation')).toBeInTheDocument()
    expect(screen.getByLabelText('Título da novel')).toBeInTheDocument()
  })

  it('switches between the two menu destinations', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Capítulos' }))
    expect(screen.getByRole('heading', { level: 2, name: 'Capítulos' })).toBeInTheDocument()
    expect(screen.getByLabelText('Endereço da novel')).toBeInTheDocument()
    expect(screen.queryByLabelText('Título da novel')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Descobrir novel' }))
    expect(screen.getByLabelText('Título da novel')).toBeInTheDocument()
  })

  it('opens a discovery site in Capítulos via openWork, not target=_blank', async () => {
    const user = userEvent.setup()
    vi.mocked(createDiscovery).mockResolvedValue({
      id: 'd1',
      outcome: 'single',
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: [],
    })
    vi.mocked(searchDiscoverySites).mockResolvedValue({
      id: 'd1',
      outcome: 'single',
      candidates: [{ id: 'k1', original_title: RODYA }],
      selected_candidate_id: 'k1',
      sites: [{ rank: 1, title: 'Kakuyomu', url: SITE_URL }],
    })
    vi.mocked(openWork).mockResolvedValue({
      id: 'w1',
      source_url: SITE_URL,
      already_existed: false,
      chapters: [{ id: 'c1', title: '第1話', order_index: 0 }],
    })

    render(<App />)
    await user.type(screen.getByLabelText('Título da novel'), 'Rodya')
    await user.click(screen.getByRole('button', { name: 'Descobrir' }))
    await user.click(await screen.findByRole('button', { name: 'Procurar sites com novel' }))
    await user.click(await screen.findByRole('button', { name: /Kakuyomu/ }))

    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    await waitFor(() => expect(openWork).toHaveBeenCalledWith(SITE_URL))
    expect(screen.getByRole('heading', { level: 2, name: 'Capítulos' })).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: '第1話' })).toBeInTheDocument()
  })
})
