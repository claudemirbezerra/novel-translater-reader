// The only module that talks to the network, and only to the backend API.
// The browser never downloads HTML from a novel site (constitution, V).

import type {
  ApiErrorBody,
  ChapterReading,
  ChapterRequest,
  ChapterRequestResult,
  Discovery,
  DiscoveryRequest,
  Position,
  Preferences,
  Work,
  WorkSummary,
} from './types'

export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

export class RequestAbortedError extends Error {
  constructor() {
    super('request aborted')
    this.name = 'RequestAbortedError'
  }
}

async function request<T>(
  path: string,
  init: { method?: 'GET' | 'POST' | 'PUT'; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  if (!path.startsWith('/api/')) {
    throw new Error(`API paths must start with /api/: ${path}`)
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: init.method ?? 'GET',
      headers: init.body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      signal: init.signal,
    })
  } catch (error) {
    if (
      init.signal?.aborted ||
      (error instanceof DOMException && error.name === 'AbortError') ||
      (error instanceof Error && error.name === 'AbortError')
    ) {
      throw new RequestAbortedError()
    }
    throw new ApiError(0, 'network_error', 'Não foi possível falar com o servidor.')
  }

  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as Partial<ApiErrorBody> | null
    throw new ApiError(
      response.status,
      error?.code ?? 'internal_error',
      error?.message ?? 'Erro inesperado.',
    )
  }
  return (await response.json()) as T
}

const id = encodeURIComponent

export const getPreferences = () => request<Preferences>('/api/preferences')

export const putPreferences = (preferences: Preferences) =>
  request<Preferences>('/api/preferences', { method: 'PUT', body: preferences })

export const createDiscovery = (body: DiscoveryRequest) =>
  request<Discovery>('/api/discoveries', { method: 'POST', body })

export const selectDiscoveryCandidate = (discoveryId: string, candidateId: string) =>
  request<Discovery>(`/api/discoveries/${id(discoveryId)}/selection`, {
    method: 'POST',
    body: { candidate_id: candidateId },
  })

export const searchDiscoverySites = (discoveryId: string) =>
  request<Discovery>(`/api/discoveries/${id(discoveryId)}/sites`, { method: 'POST' })

export const listWorks = () => request<WorkSummary[]>('/api/works')

export const openWork = (sourceUrl: string) =>
  request<Work>('/api/works', { method: 'POST', body: { source_url: sourceUrl } })

export const getWork = (workId: string) => request<Work>(`/api/works/${id(workId)}`)

export const requestChapter = (body: ChapterRequest) =>
  request<ChapterRequestResult>('/api/chapter-requests', { method: 'POST', body })

export const readChapter = (
  workId: string,
  chapterId: string,
  signal?: AbortSignal,
  options?: { refresh?: boolean },
) => {
  const query = options?.refresh ? '?refresh=true' : ''
  return request<ChapterReading>(
    `/api/works/${id(workId)}/chapters/${id(chapterId)}${query}`,
    { signal },
  )
}

export const savePosition = (workId: string, position: Position) =>
  request<Position>(`/api/works/${id(workId)}/position`, { method: 'PUT', body: position })
