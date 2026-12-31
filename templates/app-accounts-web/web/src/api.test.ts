import { afterEach, describe, expect, test, vi } from 'vitest'

import * as api from './api'

function mockFetch(res: Response | Error) {
  const f = vi.fn(async () => {
    if (res instanceof Error) throw res
    return res
  })
  vi.stubGlobal('fetch', f)
  return f
}
const lastCall = (f: ReturnType<typeof mockFetch>) => {
  const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit]
  return { url, init }
}

afterEach(() => {
  vi.unstubAllGlobals()
  api.setUnauthorizedHandler(undefined)
})

describe('api client', () => {
  test('getInfo returns the API answer', async () => {
    const body = { base_url: 'http://localhost:8080' }
    const f = mockFetch(Response.json(body))
    await expect(api.getInfo()).resolves.toEqual(body)
    expect(lastCall(f).url).toBe('/api/info')
  })

  test('getState parses the state', async () => {
    const body = { setupDone: true, user: { username: 'admin', isAdmin: true, theme: { mode: 'default', color: null } } }
    const f = mockFetch(Response.json(body))
    await expect(api.getState()).resolves.toEqual(body)
    expect(lastCall(f).url).toBe('/api/state')
    expect(lastCall(f).init.method).toBe('GET')
  })

  test('saveTheme sends a JSON body with PUT', async () => {
    const f = mockFetch(new Response(null, { status: 204 }))
    await api.saveTheme({ mode: 'dark', color: '#059669' })
    const { url, init } = lastCall(f)
    expect(url).toBe('/api/account/theme')
    expect(init.method).toBe('PUT')
    expect(init.body).toBe(JSON.stringify({ mode: 'dark', color: '#059669' }))
    expect(new Headers(init.headers).get('Content-Type')).toBe('application/json')
  })

  test('204 resolves to undefined', async () => {
    mockFetch(new Response(null, { status: 204 }))
    await expect(api.logout()).resolves.toBeUndefined()
  })

  test('maps {"error"} bodies to ApiError with the status', async () => {
    mockFetch(Response.json({ error: 'name taken' }, { status: 409 }))
    const err = await api.register('bob', 'password1', 'password1').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(api.ApiError)
    expect((err as api.ApiError).status).toBe(409)
    expect((err as api.ApiError).message).toBe('name taken')
  })

  test('falls back to a generic message for non-JSON errors', async () => {
    mockFetch(new Response('<html>', { status: 502 }))
    await expect(api.listUsers()).rejects.toThrow('Request failed (502)')
  })

  test('network failure becomes ApiError status 0', async () => {
    mockFetch(new TypeError('failed'))
    await expect(api.listUsers()).rejects.toMatchObject({ status: 0 })
  })

  test('401 calls the unauthorized handler, except for login-style calls', async () => {
    const handler = vi.fn()
    api.setUnauthorizedHandler(handler)
    mockFetch(Response.json({ error: 'expired' }, { status: 401 }))
    await expect(api.listUsers()).rejects.toThrow('expired')
    expect(handler).toHaveBeenCalledTimes(1)
    mockFetch(Response.json({ error: 'wrong password' }, { status: 401 }))
    await expect(api.login('a', 'b')).rejects.toThrow('wrong password')
    await expect(api.changePassword('a', 'b', 'b')).rejects.toThrow()
    expect(handler).toHaveBeenCalledTimes(1)
  })

  test('admin reset endpoint', async () => {
    const f = mockFetch(new Response(null, { status: 204 }))
    await api.resetUserPassword(7, 'KEY', 'newpassword', 'newpassword')
    expect(lastCall(f).url).toBe('/api/admin/users/7/password')
    expect(lastCall(f).init.method).toBe('POST')
  })

  test('checkPassword enforces length and match', () => {
    expect(api.checkPassword('short', 'short')).toMatch(/at least 8/)
    expect(api.checkPassword('longenough', 'different1')).toMatch(/do not match/)
    expect(api.checkPassword('longenough', 'longenough')).toBeNull()
  })
})
