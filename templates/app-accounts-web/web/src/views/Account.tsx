import { useState, type FormEvent } from 'react'

import * as api from '../api'
import { ErrorNote, useAction } from '../components/ui'

function ChangePassword() {
  const [current, setCurrent] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [done, setDone] = useState(false)
  const { busy, error, setError, run } = useAction()

  async function submit(e: FormEvent) {
    e.preventDefault()
    setDone(false)
    const bad = api.checkPassword(password, confirm)
    if (bad) return setError(bad)
    const r = await run(async () => { await api.changePassword(current, password, confirm); return true })
    if (r) {
      setDone(true)
      setCurrent(''); setPassword(''); setConfirm('')
    }
  }

  return (
    <form className="card stack" onSubmit={(e) => void submit(e)}>
      <h2>Change password</h2>
      <label className="field"><span className="field-label">Current password</span>
        <input className="input" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required /></label>
      <label className="field"><span className="field-label">New password</span>
        <input className="input" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
      <label className="field"><span className="field-label">Confirm new password</span>
        <input className="input" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required /></label>
      {error && <ErrorNote error={error} />}
      {done && <div className="note ok" role="status">Password changed. Your other sessions were signed out.</div>}
      <div><button className="btn primary" disabled={busy}>{busy ? 'Saving...' : 'Change password'}</button></div>
    </form>
  )
}

export function Account({ user }: { user: api.User }) {
  return (
    <section className="stack">
      <div className="page-head"><h1>Account</h1><span className="muted">{user.username}</span></div>
      <ChangePassword />
    </section>
  )
}
