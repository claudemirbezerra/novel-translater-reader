import { useEffect, useRef, useState } from 'react'
import { ApiError, readChapter, RequestAbortedError } from '../api/client'
import { voidPositionSave } from '../api/positionQueue'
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
// Reprocessar calls GET with refresh=true without wiping the current text until
// a successful response arrives (or a hard failure with no useful body).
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
  const [reprocessing, setReprocessing] = useState(false)
  const paragraphRefs = useRef<(HTMLParagraphElement | null)[]>([])
  const reprocessController = useRef<AbortController | null>(null)
  // Read when the chapter loads; a later change of these props must not rerun the effect.
  const startRef = useRef(startParagraph)
  const savedRef = useRef(onPositionSaved)
  useEffect(() => {
    startRef.current = startParagraph
    savedRef.current = onPositionSaved
  })

  useEffect(() => {
    reprocessController.current?.abort()
    reprocessController.current = null
    setReprocessing(false)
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
      reprocessController.current?.abort()
      reprocessController.current = null
    }
  }, [workId, chapterId])

  // The reading in state can still be the previous chapter's for one render after
  // chapterId changes; only a reading of this work and chapter counts.
  const current =
    reading && reading.id === chapterId && reading.work_id === workId ? reading : null

  useEffect(() => {
    if (!current || current.paragraphs.length === 0) return
    const last = current.paragraphs.length - 1
    const start = Math.min(Math.max(startRef.current, 0), last)

    let lastSaved = -1
    let pending: number | null = null
    let timer: ReturnType<typeof setTimeout> | undefined

    function persist(index: number) {
      if (index === lastSaved) return
      lastSaved = index
      void voidPositionSave(workId, { chapter_id: chapterId, paragraph_index: index }).then(
        (saved) => {
          if (saved) savedRef.current?.(saved)
        },
      )
    }

    // First paragraph that starts on screen. A paragraph cut off at the top is not where
    // the reader is; if only one long paragraph fills the screen, that one is.
    function topmostParagraph(): number | null {
      const height = window.innerHeight || document.documentElement.clientHeight
      let spanning: number | null = null
      for (let index = 0; index < paragraphRefs.current.length; index += 1) {
        const element = paragraphRefs.current[index]
        if (!element) continue
        const { top, bottom } = element.getBoundingClientRect()
        if (bottom <= 0) continue
        if (top >= height) break
        if (top >= -2) return index
        if (spanning === null) spanning = index
      }
      return spanning
    }

    // Scrolling moves the reading point even when no paragraph enters or leaves the
    // screen, and every browser has a scroll event, so there is nothing to polyfill.
    function onScroll() {
      const index = topmostParagraph()
      if (index === null) return
      pending = index
      clearTimeout(timer)
      timer = setTimeout(() => {
        const settled = pending
        pending = null
        if (settled !== null) persist(settled)
      }, SAVE_DELAY_MS)
    }

    if (start > 0) paragraphRefs.current[start]?.scrollIntoView?.({ block: 'start' })
    persist(start)

    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
      clearTimeout(timer)
      // Leaving the chapter right after a scroll must not lose the last point.
      if (pending !== null) persist(pending)
    }
  }, [current, workId, chapterId])

  async function reprocess() {
    if (reprocessing) return
    const controller = new AbortController()
    reprocessController.current = controller
    setReprocessing(true)
    setError(null)
    try {
      const result = await readChapter(workId, chapterId, controller.signal, {
        refresh: true,
      })
      if (controller.signal.aborted) return
      setReading(result)
    } catch (e: unknown) {
      if (e instanceof RequestAbortedError || controller.signal.aborted) return
      setError(messageOf(e))
    } finally {
      if (reprocessController.current === controller) {
        reprocessController.current = null
      }
      setReprocessing(false)
    }
  }

  // Title from the ordered list so previous/next still name the chapter when
  // the reading request is loading or failed (same error text for every chapter).
  // Prefer title_pt so Capítulos and Reader stay aligned before the API responds.
  const listChapter = chapters.find((chapter) => chapter.id === chapterId)
  const listTitle = listChapter ? listChapter.title_pt || listChapter.title : undefined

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
        {current && (
          <button
            type="button"
            className="reader-reprocess"
            disabled={reprocessing}
            onClick={() => {
              void reprocess()
            }}
          >
            {reprocessing ? 'Reprocessando…' : 'Reprocessar'}
          </button>
        )}
      </div>

      {listTitle && !current && <h2>{listTitle}</h2>}
      {busy && !current && !error && <p>Carregando…</p>}
      {reprocessing && current && <p role="status">Regenerando tradução…</p>}
      {error && <p role="alert">{error}</p>}
      {current?.warning && <p role="status">{current.warning}</p>}

      {current && (
        <article aria-label={current.title}>
          <h2>{current.title}</h2>
          {current.paragraphs.map((paragraph, index) => (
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
