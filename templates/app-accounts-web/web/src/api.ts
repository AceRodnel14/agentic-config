// Typed client for the Go API (accounts overlay). Same origin in production (embedded UI),
// proxied to the Go server by `npm run dev`.
import type { Theme } from './theme'

export type { Theme, ThemeMode } from './theme'
export type Info = { base_url: string }
export type User = { username: string; isAdmin: boolean; theme: Theme }
export type AppState = { setupDone: boolean; user: User | null }
export type AdminUser = { id: number; username: string; isAdmin: boolean; createdAt: string }

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

let onUnauthorized: (() => void) | undefined
/** Called when a request that needs a session gets 401 (expired or revoked session). */
export function setUnauthorizedHandler(fn: (() => void) | undefined): void {
  onUnauthorized = fn
}

type Opts = { body?: unknown; keepOn401?: boolean }

async function request<T>(method: string, path: string, opts: Opts = {}): Promise<T> {
  const init: RequestInit = { method, credentials: 'same-origin', headers: { Accept: 'application/json' } }
  if (opts.body !== undefined) {
    init.headers = { ...init.headers, 'Content-Type': 'application/json' }
    init.body = JSON.stringify(opts.body)
  }
  let res: Response
  try {
    res = await fetch(path, init)
  } catch {
    throw new ApiError(0, 'Cannot reach the server')
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const data = (await res.json()) as { error?: unknown }
      if (typeof data.error === 'string' && data.error) message = data.error
    } catch {
      /* non-JSON error body: keep the generic message */
    }
    if (res.status === 401 && !opts.keepOn401) onUnauthorized?.()
    throw new ApiError(res.status, message)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

/** Same rule as the server: at least 8 characters, and both entries equal. */
export function checkPassword(password: string, confirm: string): string | null {
  if (password.length < 8) return 'Password must be at least 8 characters'
  if (password !== confirm) return 'Passwords do not match'
  return null
}

export const getInfo = () => request<Info>('GET', '/api/info')
export const getState = () => request<AppState>('GET', '/api/state')
export const setup = (password: string, confirm: string) =>
  request<{ masterKey: string }>('POST', '/api/setup', { body: { password, confirm }, keepOn401: true })
export const register = (username: string, password: string, confirm: string) =>
  request<void>('POST', '/api/register', { body: { username, password, confirm }, keepOn401: true })
export const login = (username: string, password: string) =>
  request<void>('POST', '/api/login', { body: { username, password }, keepOn401: true })
export const logout = () => request<void>('POST', '/api/logout', { keepOn401: true })

export const changePassword = (currentPassword: string, password: string, confirm: string) =>
  request<void>('POST', '/api/account/password', { body: { currentPassword, password, confirm }, keepOn401: true })
export const saveTheme = (theme: Theme) => request<void>('PUT', '/api/account/theme', { body: theme })

export const listUsers = () => request<AdminUser[]>('GET', '/api/admin/users')
export const resetUserPassword = (id: number, masterKey: string, password: string, confirm: string) =>
  request<void>('POST', `/api/admin/users/${id}/password`, { body: { masterKey, password, confirm }, keepOn401: true })
