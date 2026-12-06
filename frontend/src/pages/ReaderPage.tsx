import { useEffect, useState } from 'react'
import { ApiError, readChapter, RequestAbortedError } from '../api/client'
import type { ChapterReading, ChapterSummary } from '../api/types'
import ChapterNav from '../components/ChapterNav'

const GENERIC_ERROR = 'Algo deu errado. Tente de novo.'

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR
}

// Reader: Portuguese paragraphs of one chapter, with previous / next / list
// navigation from the ordered chapter list of this work.
// AbortController cancels an in-flight GET when StrictMode remounts or the
// chapter changes, so a discarded effect cannot start a second paid generation.
export default function ReaderPage({
  workId,
  chapterId,
  chapters,
  onBack,
  onNavigate,
}: {
  workId: string
  chapterId: string
  chapters: ChapterSummary[]
  onBack: () => void
  onNavigate: (chapterId: string) => void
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

  // Title from the ordered list so previous/next still name the chapter when
  // the reading request is loading or failed (same error text for every chapter).
  const listTitle = chapters.find((chapter) => chapter.id === chapterId)?.title

  return (
    <section className="reader">
      <div className="reader-toolbar">
        <ChapterNav
          chapters={chapters}
          currentChapterId={chapterId}
          onPrevious={onNavigate}
          onNext={onNavigate}
          onBackToList={onBack}
        />
      </div>

      {listTitle && !reading && <h2>{listTitle}</h2>}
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
