import type { Theme } from '../api/types'

interface Props {
  theme: Theme
  onToggle: () => void
  disabled?: boolean
}

// One quiet button in the header. It names the theme it switches to, so the
// label never competes with the chapter text (constitution, III).
export default function ThemeToggle({ theme, onToggle, disabled = false }: Props) {
  const label = theme === 'light' ? 'Tema noturno' : 'Tema claro'
  return (
    <button type="button" className="theme-toggle" disabled={disabled} onClick={onToggle}>
      {label}
    </button>
  )
}
