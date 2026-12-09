// Types mirror specs/001-portuguese-novel-reader/contracts/openapi.yaml.
// Change this file only together with the contract.

export type ErrorCode =
  | 'invalid_url'
  | 'unreachable'
  | 'no_chapters'
  | 'chapter_empty'
  | 'not_found'
  | 'conflict'
  | 'invalid_request'
  | 'internal_error'

export interface ApiErrorBody {
  code: ErrorCode
  message: string
}

export type Theme = 'light' | 'night'

export type ChapterSort = 'source' | 'reversed'

export interface Preferences {
  theme: Theme
  chapter_sort: ChapterSort
}

export type DiscoveryOutcome =
  | 'single'
  | 'ambiguous'
  | 'unrecognized'
  | 'no_published_title'
  | 'empty_title'

export interface DiscoveryRequest {
  title: string
}

export interface DiscoveryCandidate {
  id: string
  original_title: string
}

export interface Site {
  rank: number
  title: string
  url: string
  snippet?: string
}

export interface Discovery {
  id: string
  outcome: DiscoveryOutcome
  candidates: DiscoveryCandidate[]
  selected_candidate_id?: string | null
  sites: Site[]
  target_language?: string | null
  search_error?: { message: string }
  notice?: string
}

export interface Position {
  chapter_id: string
  paragraph_index: number
}

export interface ChapterSummary {
  id: string
  title: string
  title_pt?: string | null
  order_index: number
}

export interface ChapterRequest {
  query: string
  work_id?: string
  source_url?: string
}

export interface ChapterRequestResult {
  matches: ChapterSummary[]
  work?: Work | null
  message?: string | null
}

export interface WorkSummary {
  id: string
  source_url: string
  source_title?: string | null
  title_pt?: string | null
  position?: Position | null
}

export interface Work {
  id: string
  source_url: string
  source_title?: string | null
  title_pt?: string | null
  already_existed: boolean
  chapters: ChapterSummary[]
  chapters_incomplete?: boolean
  position?: Position | null
}

export interface ChapterReading {
  id: string
  work_id: string
  title: string
  title_pt?: string | null
  order_index: number
  paragraphs: string[]
  served_from_cache: boolean
  source_was_portuguese: boolean
  prompt_version?: string | null
  warning?: string | null
}
