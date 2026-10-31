import { useEffect, useState } from 'react'

import { getInfo, type Info } from './api'
import { Appearance } from './components/Appearance'
import { Logo } from './components/Logo'
import { Menu } from './components/Menu'
import { ErrorNote, Modal, Spinner, errMsg } from './components/ui'

export function App() {
  const [info, setInfo] = useState<Info>()
  const [error, setError] = useState<string>()
  const [appearance, setAppearance] = useState(false)

  useEffect(() => {
    getInfo().then(setInfo, (e: unknown) => setError(errMsg(e)))
  }, [])

  return (
    <>
      <header className="topbar">
        <span className="brand">
          <Logo height={28} /> app
        </span>
        <Menu label="Menu" items={[{ label: 'Appearance', onClick: () => setAppearance(true) }]} />
      </header>
      <main className="page">
        {error && <ErrorNote error={error} />}
        {!info && !error && <Spinner />}
        {info && <p>Served at {info.base_url}</p>}
      </main>
      {appearance && (
        <Modal title="Appearance" onClose={() => setAppearance(false)}>
          <Appearance />
        </Modal>
      )}
    </>
  )
}
