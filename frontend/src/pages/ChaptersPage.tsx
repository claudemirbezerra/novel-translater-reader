import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, getWork, listWorks, openWork, requestChapter } from '../api/client'
import type { ChapterSort, ChapterSummary, Position, Work, WorkSummary } from '../api/types'
import { orderChapters } from '../lib/chapterOrder'
import ReaderPage from './ReaderPage'

const GENERIC_ERROR = 'Algo deu errado. Tente de novo.'

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR
}

function workDisplayName(work: {
  title_pt?: string | null
  source_title?: string | null
  source_url: string
}): string {
  return work.title_pt || work.source_title || work.source_url
}

function chapterDisplayTitle(chapter: { title_pt?: string | null; title: string }): string {
  return chapter.title_pt || chapter.title
}

type Props = {
  initialSourceUrl?: string | null
  onInitialUrlConsumed?: () => void
  chapterSort?: ChapterSort
  onChapterSortChange?: (sort: ChapterSort) => void | Promise<void>
}

// Capítulos: the shelf of works already opened, the address form, and the chapter
// list of one work in display order (source or reversed). Opening a chapter shows
// the literary reading. Only the backend API is called (constitution, V).
export default function ChaptersPage({
  initialSourceUrl,
  onInitialUrlConsumed,
  chapterSort = 'source',
  onChapterSortChange,
}: Props) {
  const [shelf, setShelf] = useState<WorkSummary[] | null>(null)
  const [shelfError, setShelfError] = useState<string | null>(null)
  const [url, setUrl] = useState('')
  const [work, setWork] = useState<Work | null>(null)
  const [pendingSourceUrl, setPendingSourceUrl] = useState<string | null>(null)
  const [openChapterId, setOpenChapterId] = useState<string | null>(null)
  const [startParagraph, setStartParagraph] = useState(0)
  const [notice, setNotice] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [chapterQuery, setChapterQuery] = useState('')
  const [chapterMatches, setChapterMatches] = useState<ChapterSummary[] | null>(null)
  const [chapterMessage, setChapterMessage] = useState<string | null>(null)
  const [chapterBusy, setChapterBusy] = useState(false)

  useEffect(() => {
    let cancelled = false
    listWorks()
      .then((works) => {
        if (cancelled) return
        // A work opened while this request was pending is newer than the response.
        setShelf((current) => [
          ...(current ?? []).filter((c) => !works.some((w) => w.id === c.id)),
          ...works,
        ])
      })
      .catch((e: unknown) => {
        if (!cancelled) setShelfError(messageOf(e))
      })
    return () => {
      cancelled = true
    }
  }, [])

  function clearChapterRequest() {
    setChapterQuery('')
    setChapterMatches(null)
    setChapterMessage(null)
  }

  function putOnShelf(opened: Work) {
    setShelf((current) =>
      (current ?? []).some((w) => w.id === opened.id)
        ? (current ?? []).map((item) =>
            item.id === opened.id
              ? {
                  ...item,
                  source_url: opened.source_url,
                  source_title: opened.source_title,
                  title_pt: opened.title_pt,
                }
              : item,
          )
        : [
            {
              id: opened.id,
              source_url: opened.source_url,
              source_title: opened.source_title,
              title_pt: opened.title_pt,
            },
            ...(current ?? []),
          ],
    )
  }

  async function openAddress(address: string) {
    setNotice(null)
    setWork(null)
    setPendingSourceUrl(null)
    setOpenChapterId(null)
    clearChapterRequest()
    setBusy(true)
    setError(null)
    try {
      const opened = await openWork(address)
      setWork(opened)
      setUrl(opened.source_url)
      putOnShelf(opened)
      if (opened.already_existed) setNotice('Esta obra já estava na prateleira.')
    } catch (e) {
      setError(messageOf(e))
      if (e instanceof ApiError && e.code === 'no_chapters') {
        setPendingSourceUrl(address)
        setUrl(address)
      }
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (!initialSourceUrl) return
    const address = initialSourceUrl
    onInitialUrlConsumed?.()
    void openAddress(address)
    // Only react to a newly provided discovery URL.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- open once per handoff
  }, [initialSourceUrl])

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    const address = url.trim()
    if (!address) {
      setError('Informe o endereço da página da novel.')
      return
    }
    await openAddress(address)
  }

  async function onPick(workId: string) {
    setNotice(null)
    setWork(null)
    setPendingSourceUrl(null)
    setOpenChapterId(null)
    clearChapterRequest()
    setBusy(true)
    setError(null)
    try {
      const opened = await getWork(workId)
      setWork(opened)
      setShelf((current) =>
        current === null
          ? current
          : current.map((item) =>
              item.id === opened.id
                ? {
                    ...item,
                    source_title: opened.source_title,
                    title_pt: opened.title_pt,
                  }
                : item,
            ),
      )
    } catch (e) {
      setError(messageOf(e))
    } finally {
      setBusy(false)
    }
  }

  async function onRequestChapter(event: FormEvent) {
    event.preventDefault()
    const query = chapterQuery.trim()
    if (!query) return
    setChapterBusy(true)
    setChapterMatches(null)
    setChapterMessage(null)
    setError(null)
    try {
      const body = work
        ? { query, work_id: work.id }
        : { query, source_url: pendingSourceUrl ?? url.trim() }
      const result = await requestChapter(body)
      setChapterMatches(result.matches)
      setChapterMessage(result.message ?? null)
      if (result.work) {
        setWork(result.work)
        setPendingSourceUrl(null)
        setUrl(result.work.source_url)
        putOnShelf(result.work)
      }
    } catch (e) {
      setError(messageOf(e))
    } finally {
      setChapterBusy(false)
    }
  }

  const chapters = work ? orderChapters(work.chapters, chapterSort) : []

  // Opening the chapter where the reader stopped goes back to that paragraph;
  // any other chapter opens at its start.
  function openChapter(chapterId: string) {
    const saved = work?.position
    setStartParagraph(saved?.chapter_id === chapterId ? saved.paragraph_index : 0)
    setOpenChapterId(chapterId)
  }

  // The reader saved a new point: the work and its shelf entry follow it.
  function onPositionSaved(workId: string, position: Position) {
    setWork((current) => (current?.id === workId ? { ...current, position } : current))
    setShelf((current) =>
      current === null
        ? current
        : current.map((item) => (item.id === workId ? { ...item, position } : item)),
    )
  }

  const resumeAt = work?.position
  const resumeChapter = resumeAt ? chapters.find((c) => c.id === resumeAt.chapter_id) : undefined
  const showChapterField = work !== null || pendingSourceUrl !== null

  if (work && openChapterId) {
    return (
      <ReaderPage
        workId={work.id}
        chapterId={openChapterId}
        chapters={chapters}
        startParagraph={startParagraph}
        onPositionSaved={(position) => onPositionSaved(work.id, position)}
        onBack={() => setOpenChapterId(null)}
        onNavigate={(chapterId) => {
          setStartParagraph(0)
          setOpenChapterId(chapterId)
        }}
      />
    )
  }

  return (
    <section className="chapters">
      <h2>Capítulos</h2>
      <form onSubmit={onSubmit} noValidate>
        <label>
          Endereço da novel
          <input
            type="text"
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://…"
          />
        </label>
        <button type="submit" disabled={busy} aria-busy={busy}>
          {busy ? 'Abrindo…' : 'Abrir'}
        </button>
      </form>

      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}

      <h3>Prateleira</h3>
      {/* The warning stays: after a failed load the shelf only knows the works opened since. */}
      {shelfError && <p role="alert">{shelfError}</p>}
      {shelf === null ? (
        !shelfError && <p>Carregando…</p>
      ) : shelf.length === 0 ? (
        !shelfError && <p>Nenhuma obra aberta ainda.</p>
      ) : (
        <ul className="shelf" aria-label="Prateleira">
          {shelf.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                disabled={busy}
                aria-current={item.id === work?.id ? 'true' : undefined}
                onClick={() => void onPick(item.id)}
              >
                {workDisplayName(item)}
              </button>
              {item.position && (
                <span className="shelf-position">
                  Parou no parágrafo {item.position.paragraph_index + 1}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}

      {showChapterField && (
        <form className="chapter-request" onSubmit={(e) => void onRequestChapter(e)} noValidate>
          <label>
            Capítulo
            <input
              type="text"
              autoComplete="off"
              spellCheck={false}
              value={chapterQuery}
              onChange={(e) => setChapterQuery(e.target.value)}
              placeholder="Número ou título"
            />
          </label>
          <button type="submit" disabled={chapterBusy || busy} aria-busy={chapterBusy}>
            {chapterBusy ? 'Procurando…' : 'Pedir capítulo'}
          </button>
        </form>
      )}

      {chapterMessage && <p role="status">{chapterMessage}</p>}
      {chapterMatches && chapterMatches.length > 0 && (
        <ul className="chapter-matches" aria-label="Escolha o capítulo">
          {chapterMatches.map((match) => (
            <li key={match.id}>
              <button
                type="button"
                disabled={busy || !work}
                onClick={() => openChapter(match.id)}
              >
                {chapterDisplayTitle(match)}
              </button>
            </li>
          ))}
        </ul>
      )}

      {work && (
        <div className="result">
          <h3>{workDisplayName(work)}</h3>
          {work.chapters_incomplete && (
            <p role="status" className="chapters-incomplete">
              A lista de capítulos pode estar incompleta.
            </p>
          )}
          {resumeAt && resumeChapter && (
            <button
              type="button"
              className="resume"
              disabled={busy}
              onClick={() => openChapter(resumeChapter.id)}
            >
              Continuar leitura: {chapterDisplayTitle(resumeChapter)} (parágrafo{' '}
              {resumeAt.paragraph_index + 1})
            </button>
          )}
          <div className="chapter-sort">
            <label>
              Ordem da lista
              <select
                value={chapterSort}
                disabled={busy || !onChapterSortChange}
                onChange={(e) => {
                  const next = e.target.value as ChapterSort
                  if (next === 'source' || next === 'reversed') {
                    void onChapterSortChange?.(next)
                  }
                }}
              >
                <option value="source">Mais antigos primeiro</option>
                <option value="reversed">Mais recentes primeiro</option>
              </select>
            </label>
          </div>
          <ol className="chapter-list" aria-label="Capítulos da obra">
            {chapters.map((chapter) => (
              <li key={chapter.id}>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => openChapter(chapter.id)}
                >
                  {chapterDisplayTitle(chapter)}
                </button>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  )
}
