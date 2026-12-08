import { useState } from 'react'
import type { FormEvent } from 'react'
import {
  ApiError,
  createDiscovery,
  searchDiscoverySites,
  selectDiscoveryCandidate,
} from '../api/client'
import type { Discovery, Site } from '../api/types'

const NOTICES = {
  empty_title: 'Digite o título de uma novel para descobrir o título original.',
  unrecognized: 'Novel não reconhecida. Confira o título digitado e tente de novo.',
  no_published_title: 'Não há nome original publicado para este título.',
} as const

function isWebUrl(url: string): boolean {
  try {
    const { protocol } = new URL(url)
    return protocol === 'http:' || protocol === 'https:'
  } catch {
    return false
  }
}

function SitesList({
  sites,
  onOpenSite,
}: {
  sites: Site[]
  onOpenSite?: (url: string) => void
}) {
  if (sites.length === 0) return null
  return (
    <ol className="sites">
      {sites.map((site) => (
        <li key={site.rank}>
          {isWebUrl(site.url) && onOpenSite ? (
            <button type="button" className="site-open" onClick={() => onOpenSite(site.url)}>
              <span className="site-title">{site.title}</span>
              <span className="site-url">{site.url}</span>
            </button>
          ) : (
            <span>
              <span className="site-title">{site.title}</span>
              <span className="site-url">{site.url}</span>
            </span>
          )}
        </li>
      ))}
    </ol>
  )
}

type Props = {
  onOpenSite?: (url: string) => void
}

// Descobrir novel: published original name, then sites on demand.
export default function DiscoverPage({ onOpenSite }: Props) {
  const [title, setTitle] = useState('')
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
    void run(() => createDiscovery({ title }))
  }

  const searchErrorOnly =
    discovery?.search_error && discovery.candidates.length === 0
      ? discovery.search_error.message
      : null
  const sitesSearchError =
    discovery?.search_error && discovery.candidates.length > 0
      ? discovery.search_error.message
      : null
  const outcomeNotice =
    discovery && !searchErrorOnly && discovery.outcome in NOTICES
      ? NOTICES[discovery.outcome as keyof typeof NOTICES]
      : null
  const singleTitle =
    discovery?.outcome === 'single' ? discovery.candidates[0]?.original_title : undefined
  const sitesReady =
    Boolean(discovery?.selected_candidate_id) &&
    (discovery?.outcome === 'single' || discovery?.outcome === 'ambiguous')
  const confirmedTitle =
    singleTitle ||
    (discovery?.outcome === 'ambiguous' && discovery.selected_candidate_id
      ? discovery.candidates.find((c) => c.id === discovery.selected_candidate_id)?.original_title
      : undefined)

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
        <button type="submit" disabled={busy} aria-busy={busy}>
          {busy ? 'Buscando…' : 'Descobrir'}
        </button>
      </form>

      {error && <p role="alert">{error}</p>}
      {searchErrorOnly && <p role="alert">{searchErrorOnly}</p>}
      {outcomeNotice && <p role="status">{outcomeNotice}</p>}
      {discovery?.notice && <p role="status">{discovery.notice}</p>}

      {discovery?.outcome === 'single' && singleTitle && (
        <div className="result">
          <p className="original-title">{singleTitle}</p>
          <button
            type="button"
            disabled={busy}
            onClick={() => void run(() => searchDiscoverySites(discovery.id))}
          >
            Procurar sites com novel
          </button>
          {sitesSearchError && <p role="alert">{sitesSearchError}</p>}
          <SitesList sites={discovery.sites} onOpenSite={onOpenSite} />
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
                  disabled={busy}
                  aria-pressed={candidate.id === discovery.selected_candidate_id}
                  onClick={() =>
                    void run(() => selectDiscoveryCandidate(discovery.id, candidate.id))
                  }
                >
                  {candidate.original_title}
                </button>
              </li>
            ))}
          </ul>
          {confirmedTitle && <p className="original-title">{confirmedTitle}</p>}
          {sitesReady && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void run(() => searchDiscoverySites(discovery.id))}
            >
              Procurar sites com novel
            </button>
          )}
          {sitesSearchError && <p role="alert">{sitesSearchError}</p>}
          <SitesList sites={discovery.sites} onOpenSite={onOpenSite} />
        </div>
      )}
    </section>
  )
}
