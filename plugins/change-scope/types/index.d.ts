// A = added, M = modified, D = deleted (vs the base), ? = untracked
export type ChangeStatus = 'A' | 'M' | 'D' | '?'

export type ChangedFile = {
  path: string
  status: ChangeStatus
  added?: number
  removed?: number
  isUncommitted: boolean
}

export type ChangeSet = {
  branch: string
  base: string
  files: ChangedFile[]
}

declare module 'claude-code' {
  interface PluginState {
    'change-scope': {
      changes: ChangeSet | null
      hasOpened: boolean
      // Temp paths this session created (the last 200); deleting them needs no prompt.
      created: string[]
    }
  }
}
