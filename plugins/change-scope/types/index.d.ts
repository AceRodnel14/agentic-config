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

// Session delete trust: granted by approving a delete ask; lapses 30 min after lastActiveAt.
export type DeleteTrust = {
  isGranted: boolean
  // ms ($.clock.now()) of the person's last message or approval.
  lastActiveAt: number
  // The real working directory it was granted in; another one does not carry it.
  cwd: string
}

declare module 'claude-code' {
  interface PluginState {
    'change-scope': {
      changes: ChangeSet | null
      hasOpened: boolean
      // Temp paths this session created (the last 200); deleting them needs no prompt.
      created: string[]
      trust: DeleteTrust
      // tool_use_ids (last 50) of delete calls that asked, and that passed under trust.
      askedCalls: string[]
      trustedCalls: string[]
    }
  }
}
