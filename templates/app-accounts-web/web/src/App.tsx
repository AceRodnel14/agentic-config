import { useCallback, useEffect, useState } from 'react'

import * as api from './api'
import { Appearance } from './components/Appearance'
import { Logo } from './components/Logo'
import { Menu } from './components/Menu'
import { ErrorNote, Icon, Modal, Spinner, errMsg } from './components/ui'
import { applyTheme, cacheTheme, normalizeTheme } from './theme'
import { Account } from './views/Account'
import { Admin } from './views/Admin'
import { AuthView, SetupView } from './views/AuthViews'

type View = 'home' | 'account' | 'admin'

function Home() {
  const [info, setInfo] = useState<api.Info>()
  const [error, setError] = useState<string>()
  useEffect(() => {
    api.getInfo().then(setInfo, (e: unknown) => setError(errMsg(e)))
  }, [])
  return (
    <section>
      {error && <ErrorNote error={error} />}
      {!info && !error && <Spinner />}
      {info && <p>Served at {info.base_url}</p>}
    </section>
  )
}

function Shell({ user, onLogout }: { user: api.User; onLogout: () => void }) {
  const [view, setView] = useState<View>('home')
  const [appearance, setAppearance] = useState(false)
  const items = [
    { label: 'Home', onClick: () => setView('home') },
    { label: 'Account', onClick: () => setView('account') },
    ...(user.isAdmin ? [{ label: 'Users', onClick: () => setView('admin') }] : []),
    { label: 'Appearance', onClick: () => setAppearance(true) },
    { label: <><Icon name="logout" /> Log out</>, onClick: onLogout },
  ]
  return (
    <>
      <header className="topbar">
        <span className="brand">
          <Logo height={28} /> app
        </span>
        <Menu ariaLabel="User menu" label={<><Icon name="user" /> {user.username}</>} items={items} />
      </header>
      <main className="page">
        {view === 'home' && <Home />}
        {view === 'account' && <Account user={user} />}
        {view === 'admin' && (user.isAdmin ? <Admin /> : <ErrorNote error="Admins only" />)}
      </main>
      {appearance && (
        <Modal title="Appearance" onClose={() => setAppearance(false)}>
          <Appearance onSave={api.saveTheme} />
        </Modal>
      )}
    </>
  )
}

export function App() {
  const [state, setState] = useState<api.AppState | null>(null)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const s = await api.getState()
      if (s.user) {
        const theme = normalizeTheme(s.user.theme)
        applyTheme(theme)
        cacheTheme(theme)
      }
      setError(null)
      setState(s)
    } catch (e) {
      setError(errMsg(e))
    }
  }, [])

  useEffect(() => {
    api.setUnauthorizedHandler(() => void refresh())
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial load of server state
    void refresh()
    return () => api.setUnauthorizedHandler(undefined)
  }, [refresh])

  async function logout() {
    try { await api.logout() } catch { /* session may already be gone */ }
    await refresh()
  }

  if (error && !state) return <main className="auth"><div className="card auth-card"><ErrorNote error={error} onRetry={() => void refresh()} /></div></main>
  if (!state) return <main className="auth"><Spinner /></main>
  if (!state.setupDone) return <SetupView onDone={() => void refresh()} />
  if (!state.user) return <AuthView onDone={() => void refresh()} />
  return <Shell user={state.user} onLogout={() => void logout()} />
}
