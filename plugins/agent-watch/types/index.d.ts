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
  // Short name: the spawn's `name`, else the type without its `plugin:` prefix. Absent on agents
  // stored before this field existed.
  name?: string
  // Start order among agents without a role crab, for their spare colour.
  spare?: number
  // From the latest model response (`turn.step`): the model that answered and its context fill.
  liveModel?: string
  ctxPct?: number
  // Estimated API cost so far in USD; absent while unknown (no response yet, model not priced).
  costUsd?: number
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
