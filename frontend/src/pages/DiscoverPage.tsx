import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, createDiscovery, selectDiscoveryCandidate } from '../api/client'
import type { Discovery } from '../api/types'

const NOTICES = {
  empty_title: 'Digite o título de uma novel para descobrir o título original.',
  unrecognized: 'Novel não reconhecida. Confira o título digitado e tente de novo.',
  no_published_title: 'Não há nome original publicado para este título.',
} as const

// Descobrir novel: published original name. Sites come in a later step.
export default function DiscoverPage() {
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
  const outcomeNotice =
    discovery && !searchErrorOnly && discovery.outcome in NOTICES
      ? NOTICES[discovery.outcome as keyof typeof NOTICES]
      : null
  const singleTitle =
    discovery?.outcome === 'single' ? discovery.candidates[0]?.original_title : undefined
  const sitesReady =
    discovery?.outcome === 'ambiguous' && Boolean(discovery.selected_candidate_id)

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

      {singleTitle && (
        <div className="result">
          <p className="original-title">{singleTitle}</p>
          {/* Sites search is wired in US2; the control is visible and idle for now. */}
          <button type="button">Procurar sites com novel</button>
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
          {sitesReady && <button type="button">Procurar sites com novel</button>}
        </div>
      )}
    </section>
  )
}
