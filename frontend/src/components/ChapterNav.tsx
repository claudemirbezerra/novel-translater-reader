import type { ChapterSummary } from '../api/types'

// Chapter chrome: previous, next, and back to the ordered list for this work.
// Neighbors come from order_index; the first has no previous, the last no next.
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
  const ordered = [...chapters].sort((a, b) => a.order_index - b.order_index)
  const index = ordered.findIndex((chapter) => chapter.id === currentChapterId)
  const previous = index > 0 ? ordered[index - 1] : null
  const next =
    index >= 0 && index < ordered.length - 1 ? ordered[index + 1] : null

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
