declare module 'claude-code' {
  interface PluginState {
    chime: {
      // Ids of subagents and teammates that are still running.
      running: string[]
      // When the last question tone was played (clock milliseconds), for the debounce.
      lastQuestionAt: number
    }
  }
}
