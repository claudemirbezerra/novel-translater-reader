import { useEffect, useRef, useState } from 'react'
import { getPreferences, putPreferences } from './api/client'
import type { ChapterSort, Theme } from './api/types'
import AppMenu from './components/AppMenu'
import type { View } from './components/AppMenu'
import ThemeToggle from './components/ThemeToggle'
import ChaptersPage from './pages/ChaptersPage'
import DiscoverPage from './pages/DiscoverPage'

const THEME_SAVE_ERROR = 'Não foi possível salvar o tema. Tente de novo.'

// App shell: title, the two-item menu, the theme control, and the page of the
// chosen destination. Preferences come from GET /api/preferences on entry;
// saving theme (and later chapter_sort) never touches the reading position.
function App() {
  const [view, setView] = useState<View>('discover')
  const [theme, setTheme] = useState<Theme>('light')
  const [chapterSort, setChapterSort] = useState<ChapterSort>('source')
  const [themeError, setThemeError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [pendingSourceUrl, setPendingSourceUrl] = useState<string | null>(null)
  // A switch made before the saved theme arrives wins over the late answer.
  const switchedByReader = useRef(false)

  useEffect(() => {
    let cancelled = false
    getPreferences()
      .then((preferences) => {
        if (!cancelled && !switchedByReader.current) {
          setTheme(preferences.theme)
          setChapterSort(preferences.chapter_sort)
        }
      })
      .catch(() => {
        // Without the saved theme the reader keeps the default (light).
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])

  async function toggleTheme() {
    const previous = theme
    const next: Theme = previous === 'light' ? 'night' : 'light'
    switchedByReader.current = true
    setThemeError(null)
    setTheme(next)
    setSaving(true)
    try {
      await putPreferences({ theme: next, chapter_sort: chapterSort })
    } catch {
      setTheme(previous)
      setThemeError(THEME_SAVE_ERROR)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <h1>Leitor de novels</h1>
        <div className="app-controls">
          <AppMenu current={view} onNavigate={setView} />
          <ThemeToggle theme={theme} onToggle={toggleTheme} disabled={saving} />
        </div>
      </header>
      {themeError && (
        <p role="alert" className="theme-error">
          {themeError}
        </p>
      )}
      <main className="app-main">
        {view === 'discover' ? (
          <DiscoverPage
            onOpenSite={(url) => {
              setPendingSourceUrl(url)
              setView('chapters')
            }}
          />
        ) : (
          <ChaptersPage
            initialSourceUrl={pendingSourceUrl}
            onInitialUrlConsumed={() => setPendingSourceUrl(null)}
            chapterSort={chapterSort}
            onChapterSortChange={async (next) => {
              const previous = chapterSort
              setChapterSort(next)
              try {
                await putPreferences({ theme, chapter_sort: next })
              } catch {
                setChapterSort(previous)
                setThemeError(THEME_SAVE_ERROR)
              }
            }}
          />
        )}
      </main>
    </div>
  )
}

export default App
