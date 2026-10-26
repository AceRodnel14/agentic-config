import { expect, test } from 'vitest'

import { getInfo } from './api'

test('getInfo returns the API answer', async () => {
  const body = { base_url: 'http://localhost:8080', https: false, client_ip: '127.0.0.1' }
  const fetcher = (async () => Response.json(body)) as typeof fetch
  await expect(getInfo(fetcher)).resolves.toEqual(body)
})

test('getInfo fails on an error status', async () => {
  const fetcher = (async () => new Response('', { status: 503 })) as typeof fetch
  await expect(getInfo(fetcher)).rejects.toThrow('503')
})
