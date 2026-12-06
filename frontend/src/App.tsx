import { useState } from 'react'
import AppMenu from './components/AppMenu'
import type { View } from './components/AppMenu'
import ChaptersPage from './pages/ChaptersPage'
import DiscoverPage from './pages/DiscoverPage'

// App shell: title, the two-item menu, and the page of the chosen destination.
function App() {
  const [view, setView] = useState<View>('discover')

  return (
    <div className="app-shell">
      <header className="app-header">
        <h1>Leitor de novels</h1>
        <AppMenu current={view} onNavigate={setView} />
      </header>
      <main className="app-main">
        {view === 'discover' ? (
          <DiscoverPage />
        ) : (
          <ChaptersPage />
        )}
      </main>
    </div>
  )
}

export default App
