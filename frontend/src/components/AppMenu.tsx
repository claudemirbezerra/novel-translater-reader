export type View = 'discover' | 'chapters'

const ITEMS: { view: View; label: string }[] = [
  { view: 'discover', label: 'Descobrir novel' },
  { view: 'chapters', label: 'Capítulos' },
]

interface Props {
  current: View
  onNavigate: (view: View) => void
}

// The two destinations of the app, in both areas (client-screens.md).
export default function AppMenu({ current, onNavigate }: Props) {
  return (
    <nav className="app-menu" aria-label="Menu principal">
      {ITEMS.map(({ view, label }) => (
        <button
          key={view}
          type="button"
          aria-current={view === current ? 'page' : undefined}
          onClick={() => onNavigate(view)}
        >
          {label}
        </button>
      ))}
    </nav>
  )
}
