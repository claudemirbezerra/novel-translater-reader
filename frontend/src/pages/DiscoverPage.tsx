import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, createDiscovery, selectDiscoveryCandidate } from '../api/client'
import type { Discovery, TargetLanguage } from '../api/types'

const LANGUAGES: { value: TargetLanguage; label: string }[] = [
  { value: 'ja', label: 'Japonês' },
  { value: 'ko', label: 'Coreano' },
]

const NOTICES = {
  empty_title: 'Digite o título de uma novel para descobrir o título original.',
  unrecognized: 'Novel não reconhecida. Confira o título digitado e tente de novo.',
  no_published_title: 'Não há título publicado no idioma escolhido.',
} as const

// A site is only a link. Anything that is not http(s) is shown as plain text.
function isWebUrl(url: string): boolean {
  try {
    const { protocol } = new URL(url)
    return protocol === 'http:' || protocol === 'https:'
  } catch {
    return false
  }
}

function Sites({ discovery }: { discovery: Discovery }) {
  if (discovery.search_error) {
    return <p role="alert">{discovery.search_error.message}</p>
  }
  if (discovery.sites.length === 0) return null
  return (
    <ol className="sites">
      {discovery.sites.map((site) => (
        <li key={site.rank}>
          {isWebUrl(site.url) ? (
            <a href={site.url} target="_blank" rel="noopener noreferrer">
              {site.title}
            </a>
          ) : (
            <span>{site.title}</span>
          )}
          {site.snippet && <p className="snippet">{site.snippet}</p>}
        </li>
      ))}
    </ol>
  )
}

// Descobrir novel: original title and up to 10 sites. It never creates a work.
export default function DiscoverPage() {
  const [title, setTitle] = useState('')
  const [language, setLanguage] = useState<TargetLanguage>('ja')
  const [discovery, setDiscovery] = useState<Discovery | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function run(request: () => Promise<Discovery>) {
    setBusy(true)
    setError(null)
    try {
      setDiscovery(await request())
    } catch (e) {
      setDiscovery(null)
      setError(e instanceof ApiError ? e.message : 'Algo deu errado. Tente de novo.')
    } finally {
      setBusy(false)
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    setDiscovery(null)
    void run(() => createDiscovery({ title, target_language: language }))
  }

  const original =
    discovery?.outcome === 'single' ? discovery.candidates[0]?.original_title : undefined

  return (
    <section className="discover">
      <h2>Descobrir novel</h2>
      <form onSubmit={onSubmit}>
        <label>
          Título da novel
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Em inglês ou português"
          />
        </label>
        <label>
          Idioma original
          <select value={language} onChange={(e) => setLanguage(e.target.value as TargetLanguage)}>
            {LANGUAGES.map(({ value, label }) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={busy} aria-busy={busy}>
          {busy ? 'Buscando…' : 'Descobrir'}
        </button>
      </form>

      {error && <p role="alert">{error}</p>}

      {discovery && discovery.outcome in NOTICES && (
        <p role="status">{NOTICES[discovery.outcome as keyof typeof NOTICES]}</p>
      )}

      {discovery?.notice && <p role="status">{discovery.notice}</p>}

      {original && (
        <div className="result">
          <p className="original-title" lang={discovery?.target_language}>
            {original}
          </p>
          <Sites discovery={discovery!} />
        </div>
      )}

      {discovery?.outcome === 'ambiguous' && (
        <div className="result">
          <p>Mais de uma novel combina. Escolha a sua:</p>
          <ul className="candidates">
            {discovery.candidates.map((candidate) => (
              <li key={candidate.id}>
                <button
                  type="button"
                  lang={discovery.target_language}
                  disabled={busy}
                  aria-pressed={candidate.id === discovery.selected_candidate_id}
                  onClick={() => void run(() => selectDiscoveryCandidate(discovery.id, candidate.id))}
                >
                  {candidate.original_title}
                </button>
              </li>
            ))}
          </ul>
          <Sites discovery={discovery} />
        </div>
      )}
    </section>
  )
}
