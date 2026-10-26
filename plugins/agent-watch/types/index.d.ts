export type AgentRunStatus = 'running' | 'done' | 'failed' | 'stopped'

export type WatchedAgent = {
  id: string
  toolUseId: string
  description: string
  type: string
  model: string
  parentId?: string
  isBackground: boolean
  startedAt: number
  endedAt?: number
  status: AgentRunStatus
  tools: number
  lastTool?: string
  // What the last tool call was about, e.g. a file name or a Bash description.
  activity?: string
  tokens?: number
}

export type MainRun = {
  startedAt: number
  tools: number
  lastTool?: string
  // What the last tool call was about, e.g. a file name or a Bash description.
  activity?: string
}

declare module 'claude-code' {
  interface PluginState {
    'agent-watch': {
      agents: WatchedAgent[]
      frame: number
      isBandHidden: boolean
      main: MainRun | null
    }
  }
}
