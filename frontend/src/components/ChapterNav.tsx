import type { ChapterSummary } from '../api/types'

// Chapter chrome: previous, next, and back to the list for this work.
// `chapters` is already in display order (source or reversed); neighbors follow
// that sequence, not a hard-coded ascending order_index sort.
export default function ChapterNav({
  chapters,
  currentChapterId,
  onPrevious,
  onNext,
  onBackToList,
}: {
  chapters: ChapterSummary[]
  currentChapterId: string
  onPrevious: (chapterId: string) => void
  onNext: (chapterId: string) => void
  onBackToList: () => void
}) {
  const index = chapters.findIndex((chapter) => chapter.id === currentChapterId)
  const previous = index > 0 ? chapters[index - 1] : null
  const next =
    index >= 0 && index < chapters.length - 1 ? chapters[index + 1] : null

  return (
    <nav className="chapter-nav" aria-label="Navegação do capítulo">
      {previous && (
        <button type="button" onClick={() => onPrevious(previous.id)}>
          Anterior
        </button>
      )}
      <button type="button" onClick={onBackToList}>
        Voltar à lista
      </button>
      {next && (
        <button type="button" onClick={() => onNext(next.id)}>
          Próximo
        </button>
      )}
    </nav>
  )
}
