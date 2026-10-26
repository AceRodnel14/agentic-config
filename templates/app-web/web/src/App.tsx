import { useEffect, useState } from 'react'

import { getInfo, type Info } from './api'

export function App() {
  const [info, setInfo] = useState<Info>()
  const [error, setError] = useState<string>()

  useEffect(() => {
    getInfo().then(setInfo, (e: Error) => setError(e.message))
  }, [])

  return (
    <main>
      <h1>app</h1>
      {error && <p role="alert">{error}</p>}
      {info && (
        <p>
          Served at {info.base_url} over {info.https ? 'HTTPS' : 'HTTP'} to {info.client_ip}
        </p>
      )}
    </main>
  )
}
