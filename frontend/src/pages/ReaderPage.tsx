import { useEffect, useState } from 'react'
import { ApiError, readChapter } from '../api/client'
import type { ChapterReading } from '../api/types'

const GENERIC_ERROR = 'Algo deu errado. Tente de novo.'

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR
}

// Reader: Portuguese paragraphs of one chapter. Navigation chrome is User Story 4;
// this page only loads the reading and offers a return to the list.
export default function ReaderPage({
  workId,
  chapterId,
  onBack,
}: {
  workId: string
  chapterId: string
  onBack: () => void
}) {
  const [reading, setReading] = useState<ChapterReading | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(true)

  useEffect(() => {
    let cancelled = false
    setBusy(true)
    setError(null)
    setReading(null)
    readChapter(workId, chapterId)
      .then((result) => {
        if (!cancelled) setReading(result)
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(messageOf(e))
      })
      .finally(() => {
        if (!cancelled) setBusy(false)
      })
    return () => {
      cancelled = true
    }
  }, [workId, chapterId])

  return (
    <section className="reader">
      <div className="reader-toolbar">
        <button type="button" onClick={onBack}>
          Voltar à lista
        </button>
      </div>

      {busy && !reading && !error && <p>Carregando…</p>}
      {error && <p role="alert">{error}</p>}
      {reading?.warning && <p role="status">{reading.warning}</p>}

      {reading && (
        <article aria-label={reading.title}>
          <h2>{reading.title}</h2>
          {reading.paragraphs.map((paragraph, index) => (
            <p key={index}>{paragraph}</p>
          ))}
        </article>
      )}
    </section>
  )
}
