import { useEffect, useState } from 'react'
import { ApiError, readChapter, RequestAbortedError } from '../api/client'
import type { ChapterReading } from '../api/types'

const GENERIC_ERROR = 'Algo deu errado. Tente de novo.'

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR
}

// Reader: Portuguese paragraphs of one chapter. Navigation chrome is User Story 4;
// this page only loads the reading and offers a return to the list.
// AbortController cancels an in-flight GET when StrictMode remounts or the
// chapter changes, so a discarded effect cannot start a second paid generation.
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
    const controller = new AbortController()
    setBusy(true)
    setError(null)
    setReading(null)
    readChapter(workId, chapterId, controller.signal)
      .then((result) => {
        setReading(result)
        setBusy(false)
      })
      .catch((e: unknown) => {
        if (e instanceof RequestAbortedError || controller.signal.aborted) return
        setError(messageOf(e))
        setBusy(false)
      })
    return () => {
      controller.abort()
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
