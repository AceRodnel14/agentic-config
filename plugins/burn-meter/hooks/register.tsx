import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { UsageWindow } from '../types'

const PANE = 'burn-meter'
const TITLE = 'Burn meter'
const MINUTE_MS = 60_000

const windows = atom({ plugin: 'burn-meter', key: 'windows' } as const, [])
const minute = atom({ plugin: 'burn-meter', key: 'minute' } as const, 0)

// ===== Helpers =====

export function labelOf(kind: string): string {
  return kind === 'five_hour' ? '5-hour' : kind === 'seven_day' ? 'Week' : kind
}

export function percentOf(value: unknown): number {
  return typeof value === 'number' && Number.isFinite(value) ? Math.min(100, Math.max(0, value)) : 0
}

export function resetsIn(ms: number): string {
  const minutes = Math.floor(ms / MINUTE_MS)
  if (!(minutes >= 1)) return '<1m'
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor((minutes % 1440) / 60)
  if (days > 0) return `${days}d ${hours}h`
  return `${hours}h ${minutes % 60}m`
}

export function bar(width: number, pct: number): string {
  const filled = Math.round((percentOf(pct) / 100) * width)
  return '▰'.repeat(filled) + '▱'.repeat(Math.max(0, width - filled))
}

export function colorOf(pct: number): 'success' | 'warning' | 'error' {
  return pct >= 90 ? 'error' : pct >= 70 ? 'warning' : 'success'
}

// Narrows the untrusted rate-limit list; entries without a usable kind are skipped.
export function windowsOf(limits: unknown): UsageWindow[] {
  if (!Array.isArray(limits)) return []
  const out: UsageWindow[] = []
  for (const item of limits) {
    const one = (item && typeof item === 'object' ? item : {}) as Record<string, unknown>
    if (typeof one.kind !== 'string' || !one.kind) continue
    const at = typeof one.resetsAt === 'string' ? Date.parse(one.resetsAt) : NaN
    out.push({ kind: one.kind, percent: percentOf(one.percentUsed), resetsAt: Number.isNaN(at) ? undefined : at })
  }
  return out
}

// ===== Hooks =====

// Module state: a reload starts it over (the timer is dropped with the old module).
let ticker: { cancel: () => void } | undefined

async function load($: EngineInterface) {
  const usage = await $.session.usage()
  await update($, windows, () => windowsOf(usage.rateLimits))
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await load($).catch(() => undefined)
    // No poll for data; this tick only refreshes the "resets in" text.
    ticker?.cancel()
    ticker = $.clock.every(MINUTE_MS, () => void update($, minute, n => (n + 1) % 100_000))
    // Opened once per session start; closing it stays closed until the next session.
    void $.ui.open({ id: PANE, title: TITLE })
    return started
  })

  on('session.measure', async ($, e, next) => {
    // A measure without rate limits (e.g. context only) keeps the last reading.
    if (Array.isArray(e.rateLimits)) await update($, windows, () => windowsOf(e.rateLimits))
    return next(e)
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const list = await read($, windows)
    await read($, minute)
    if (!list.length) return <Text dimColor>No usage reading yet</Text>
    const now = await $.clock.now()
    const width = Math.min(24, Math.max(6, (e.props.bodyColumns || 40) - 14))
    return (
      <Box flexDirection="column">
        {list.map(w => (
          <Box key={w.kind} flexDirection="column">
            <Box justifyContent="space-between">
              <Text bold wrap="truncate-end">
                {labelOf(w.kind)}
              </Text>
              <Text tabular>{Math.round(w.percent)}%</Text>
            </Box>
            <Text color={colorOf(w.percent)} wrap="truncate-end">
              {bar(width, w.percent)}
            </Text>
            {w.resetsAt !== undefined && (
              <Text dimColor wrap="truncate-end">
                resets in {resetsIn(w.resetsAt - now)}
              </Text>
            )}
          </Box>
        ))}
      </Box>
    )
  })
}
