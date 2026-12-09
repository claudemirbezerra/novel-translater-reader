/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, getPreferences, listWorks, putPreferences, savePosition } from '../src/api/client'
import App from '../src/App'
vi.mock('../src/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api/client')>()),
  getPreferences: vi.fn(),
  putPreferences: vi.fn(),
  savePosition: vi.fn(),
  listWorks: vi.fn(),
}))

const get = vi.mocked(getPreferences)
const put = vi.mocked(putPreferences)

function appliedTheme() {
  return document.documentElement.dataset.theme
}

beforeEach(() => {
  vi.mocked(listWorks).mockResolvedValue([])
  put.mockImplementation(async (preferences) => preferences)
})

afterEach(() => {
  delete document.documentElement.dataset.theme
})

describe('theme control', () => {
  it('asks the backend for the theme on entry and applies the saved night theme', async () => {
    get.mockResolvedValue({ theme: 'night', chapter_sort: 'source' })
    render(<App />)

    await waitFor(() => expect(appliedTheme()).toBe('night'))
    expect(get).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('button', { name: /tema claro/i })).toBeInTheDocument()
  })

  it('starts in the light theme', async () => {
    get.mockResolvedValue({ theme: 'light', chapter_sort: 'source' })
    render(<App />)

    await waitFor(() => expect(get).toHaveBeenCalled())
    expect(appliedTheme()).toBe('light')
    expect(screen.getByRole('button', { name: /tema noturno/i })).toBeInTheDocument()
  })

  it('stays in light when the preference cannot be loaded', async () => {
    get.mockRejectedValue(new ApiError(0, 'network_error', 'Não foi possível falar com o servidor.'))
    render(<App />)

    await waitFor(() => expect(get).toHaveBeenCalled())
    expect(appliedTheme()).toBe('light')
    expect(screen.getByRole('button', { name: /tema noturno/i })).toBeInTheDocument()
  })

  it('switches to night, applies it, and saves only light or night', async () => {
    get.mockResolvedValue({ theme: 'light', chapter_sort: 'source' })
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByRole('button', { name: /tema noturno/i }))

    await waitFor(() => expect(appliedTheme()).toBe('night'))
    expect(put).toHaveBeenCalledWith({ theme: 'night', chapter_sort: 'source' })
    expect(await screen.findByRole('button', { name: /tema claro/i })).toBeInTheDocument()
  })

  it('switches back to light and saves it', async () => {
    get.mockResolvedValue({ theme: 'night', chapter_sort: 'source' })
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByRole('button', { name: /tema claro/i }))

    await waitFor(() => expect(appliedTheme()).toBe('light'))
    expect(put).toHaveBeenCalledWith({ theme: 'light', chapter_sort: 'source' })
  })

  it('does not touch the reading position when the theme changes', async () => {
    get.mockResolvedValue({ theme: 'light', chapter_sort: 'source' })
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByRole('button', { name: /tema noturno/i }))
    await waitFor(() => expect(put).toHaveBeenCalled())

    expect(vi.mocked(savePosition)).not.toHaveBeenCalled()
  })

  it('goes back to the previous theme and tells the reader when saving fails', async () => {
    get.mockResolvedValue({ theme: 'light', chapter_sort: 'source' })
    put.mockRejectedValue(new ApiError(500, 'internal_error', 'Erro interno.'))
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByRole('button', { name: /tema noturno/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/tema/i)
    expect(appliedTheme()).toBe('light')
  })

  it('keeps the control in the header, next to the menu, on every destination', async () => {
    get.mockResolvedValue({ theme: 'light', chapter_sort: 'source' })
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByRole('button', { name: 'Capítulos' }))

    expect(screen.getByRole('button', { name: /tema noturno/i })).toBeInTheDocument()
  })
})

describe('long reading layout', () => {
  // jsdom computes no layout, so the stylesheet itself is the thing under test.
  // vitest runs from frontend/.
  const css = readFileSync(resolve(process.cwd(), 'src/styles/reader.css'), 'utf8')

  it('defines the light and the night palette', () => {
    expect(css).toMatch(/\[data-theme=['"]?night['"]?\]/)
    expect(css).toMatch(/--reader-bg/)
    expect(css).toMatch(/--reader-text/)
  })

  it('limits the line measure in characters and never scrolls the text sideways', () => {
    expect(css).toMatch(/max-width:\s*\d+(\.\d+)?ch/)
    expect(css).toMatch(/overflow-wrap:\s*(anywhere|break-word)/)
    expect(css).toMatch(/overflow-x:\s*hidden/)
  })

  it('uses a readable line height and a fluid font size', () => {
    expect(css).toMatch(/line-height:\s*1\.[6-9]/)
    expect(css).toMatch(/font-size:\s*clamp\(/)
  })

  it('keeps the chapter buttons large enough to tap on a phone', () => {
    expect(css).toMatch(/min-height:\s*2\.75rem/)
  })
})
