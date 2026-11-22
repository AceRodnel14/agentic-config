export type UsageWindow = {
  kind: string
  // Clamped to 0..100.
  percent: number
  // Epoch milliseconds.
  resetsAt?: number
}

declare module 'claude-code' {
  interface PluginState {
    'burn-meter': {
      windows: UsageWindow[]
      // Bumped every minute so "resets in" stays current.
      minute: number
    }
  }
}
