import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  API_BASE_URL,
  ApiError,
  createDiscovery,
  getWork,
  openWork,
  putPreferences,
  savePosition,
} from '../src/api/client'

// A factory, because a Response body can be read only once.
function mockFetch(make: () => Response | Error) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async () => {
    const result = make()
    if (result instanceof Error) throw result
    return result
  })
}

const json = (body: unknown, status = 200) => () =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

afterEach(() => {
  vi.restoreAllMocks()
})

describe('api client', () => {
  it('calls only the backend base URL', async () => {
    const spy = mockFetch(json({ id: 'w1', source_url: 'x', already_existed: false, chapters: [] }))
    await openWork('https://kakuyomu.jp/works/1177354054885391346')

    const [url, init] = spy.mock.calls[0]
    expect(String(url)).toBe(`${API_BASE_URL}/api/works`)
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({
      source_url: 'https://kakuyomu.jp/works/1177354054885391346',
    })
    // The novel address travels in the body; it is never fetched by the browser.
    expect(spy).toHaveBeenCalledTimes(1)
  })

  it('sends contract bodies and encodes path ids', async () => {
    const spy = mockFetch(json({}))
    await createDiscovery({ title: 'Rodya the hammer' })
    await putPreferences({ theme: 'night', chapter_sort: 'source' })
    await savePosition('a/b', { chapter_id: 'c1', paragraph_index: 3 })
    await getWork('w 1')

    const urls = spy.mock.calls.map(([url]) => String(url))
    expect(urls).toEqual([
      `${API_BASE_URL}/api/discoveries`,
      `${API_BASE_URL}/api/preferences`,
      `${API_BASE_URL}/api/works/a%2Fb/position`,
      `${API_BASE_URL}/api/works/w%201`,
    ])
    expect(spy.mock.calls[1][1]?.method).toBe('PUT')
    expect(spy.mock.calls[2][1]?.method).toBe('PUT')
  })

  it('turns a {code, message} error into an ApiError', async () => {
    mockFetch(json({ code: 'no_chapters', message: 'Sem capítulos.' }, 422))
    await expect(openWork('https://x.test')).rejects.toMatchObject({
      name: 'ApiError',
      status: 422,
      code: 'no_chapters',
      message: 'Sem capítulos.',
    })
  })

  it('falls back to a generic error when the body is not JSON', async () => {
    mockFetch(() => new Response('boom', { status: 500 }))
    const error = await getWork('w1').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 500, code: 'internal_error' })
  })

  it('reports an unreachable server as a network error', async () => {
    mockFetch(() => new TypeError('Failed to fetch'))
    await expect(getWork('w1')).rejects.toMatchObject({ status: 0, code: 'network_error' })
  })
})
