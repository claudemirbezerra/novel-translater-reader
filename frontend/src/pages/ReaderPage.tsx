import { useEffect, useRef, useState } from 'react'
import { ApiError, readChapter, RequestAbortedError, savePosition } from '../api/client'
import type { ChapterReading, ChapterSummary, Position } from '../api/types'
import ChapterNav from '../components/ChapterNav'

const GENERIC_ERROR = 'Algo deu errado. Tente de novo.'
// The reading point is saved once the reader rests on a paragraph, not on every scroll tick.
const SAVE_DELAY_MS = 300

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR
}

// Reader: Portuguese paragraphs of one chapter, with previous / next / list
// navigation from the ordered chapter list of this work.
// AbortController cancels an in-flight GET when StrictMode remounts or the
// chapter changes, so a discarded effect cannot start a second paid generation.
//
// The reading point: the chapter opens at `startParagraph` (the saved one, limited
// to the last paragraph), and the topmost visible paragraph is saved with
// PUT /api/works/{id}/position. Saving is best effort and never blocks reading.
export default function ReaderPage({
  workId,
  chapterId,
  chapters,
  startParagraph = 0,
  onPositionSaved,
  onBack,
  onNavigate,
}: {
  workId: string
  chapterId: string
  chapters: ChapterSummary[]
  startParagraph?: number
  onPositionSaved?: (position: Position) => void
  onBack: () => void
  onNavigate: (chapterId: string) => void
}) {
  const [reading, setReading] = useState<ChapterReading | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(true)
  const paragraphRefs = useRef<(HTMLParagraphElement | null)[]>([])
  // Read when the chapter loads; a later change of these props must not rerun the effect.
  const startRef = useRef(startParagraph)
  const savedRef = useRef(onPositionSaved)
  useEffect(() => {
    startRef.current = startParagraph
    savedRef.current = onPositionSaved
  })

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

  useEffect(() => {
    if (!reading || reading.paragraphs.length === 0) return
    const last = reading.paragraphs.length - 1
    const start = Math.min(Math.max(startRef.current, 0), last)

    let lastSaved = -1
    let pending: number | null = null
    let timer: ReturnType<typeof setTimeout> | undefined

    function persist(index: number) {
      if (index === lastSaved) return
      lastSaved = index
      const position: Position = { chapter_id: chapterId, paragraph_index: index }
      void (async () => {
        try {
          const saved = await savePosition(workId, position)
          savedRef.current?.(saved ?? position)
        } catch {
          // The reader keeps reading; the next paragraph tries again.
        }
      })()
    }

    if (start > 0) paragraphRefs.current[start]?.scrollIntoView?.({ block: 'start' })
    persist(start)

    const visible = new Set<number>()
    let observer: IntersectionObserver | undefined
    if (typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver((entries) => {
        for (const entry of entries) {
          const index = paragraphRefs.current.indexOf(entry.target as HTMLParagraphElement)
          if (index < 0) continue
          if (entry.isIntersecting) visible.add(index)
          else visible.delete(index)
        }
        if (visible.size === 0) return
        const ordered = [...visible].sort((a, b) => a - b)
        // A paragraph cut off at the top is not where the reader is: prefer the first
        // one that starts inside the screen, else the first one visible at all.
        const inside = ordered.find(
          (index) => (paragraphRefs.current[index]?.getBoundingClientRect().top ?? 0) >= -2,
        )
        pending = inside ?? ordered[0]
        clearTimeout(timer)
        timer = setTimeout(() => {
          const index = pending
          pending = null
          if (index !== null) persist(index)
        }, SAVE_DELAY_MS)
      })
      for (const element of paragraphRefs.current) if (element) observer.observe(element)
    }

    return () => {
      observer?.disconnect()
      clearTimeout(timer)
      // Leaving the chapter right after a scroll must not lose the last point.
      if (pending !== null) persist(pending)
    }
  }, [reading, workId, chapterId])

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
            <p
              key={index}
              ref={(element) => {
                paragraphRefs.current[index] = element
              }}
            >
              {paragraph}
            </p>
          ))}
        </article>
      )}
    </section>
  )
}
