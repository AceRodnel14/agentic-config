// Typed client for the Go API. Same origin in production (embedded UI), proxied in dev.
export type Info = { base_url: string; https: boolean; client_ip: string }

export async function getInfo(fetcher: typeof fetch = fetch): Promise<Info> {
  const res = await fetcher('/api/info')
  if (!res.ok) throw new Error(`GET /api/info: ${res.status}`)
  return (await res.json()) as Info
}
