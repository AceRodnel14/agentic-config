import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, RenderElement } from 'claude-code'

import type { AgentRunStatus, MainRun, WatchedAgent } from '../types'
import { crabSvg, crabText, isRole, lookOf, SPRITE } from './crabs'
import { contextPct, costOf, money } from './pricing'

const PANE = 'agent-watch'
const TITLE = 'Agents'
const TICK_MS = 150
const SPINNER = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
const STANDBY = '◌ Standby'

const agents = atom({ plugin: 'agent-watch', key: 'agents' } as const, [])
const frame = atom({ plugin: 'agent-watch', key: 'frame' } as const, 0)
const isBandHidden = atom({ plugin: 'agent-watch', key: 'isBandHidden' } as const, false)
// The main session's turn while it works; null when idle.
const main = atom({ plugin: 'agent-watch', key: 'main' } as const, null)

const ICON: Record<AgentRunStatus, string> = { running: '', done: '✓', failed: '✗', stopped: '■' }
const COLOR = { running: 'claude', done: 'success', failed: 'error', stopped: 'warning' } as const

// A bouncing three-cell block: subagents report no percentage, so the bar shows motion.
export function scanner(width: number, tick: number): string {
  const span = Math.max(1, width - 3)
  const step = tick % (2 * span)
  const at = step < span ? step : 2 * span - step
  return Array.from({ length: width }, (_, i) => (i >= at && i < at + 3 ? '▰' : '▱')).join('')
}

export function shortModel(model: string): string {
  return model.replace(/^claude-/, '').replace(/-\d{8}$/, '')
}

/** The name the pane shows: the spawn's `name`, else the type without its `plugin:` prefix. */
export function shortName(type: string, name?: string): string {
  return name?.trim() || type.replace(/^.*:/, '')
}

export function compact(n: number): string {
  return n >= 1000 ? `${(n / 1000).toFixed(n >= 10_000 ? 0 : 1)}k` : String(n)
}

export function elapsed(ms: number): string {
  const seconds = Math.max(0, Math.floor(ms / 1000))
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}

function depth(agent: WatchedAgent, list: readonly WatchedAgent[]): number {
  let level = 0
  for (let p = agent.parentId; p && level < 4; level++) {
    p = list.find(one => one.id === p)?.parentId
  }
  return level
}

// ===== Activity =====

const MAX_ACTIVITY = 60

function oneLine(text: string, max: number): string {
  // eslint-disable-next-line no-control-regex
  const clean = text.replace(/\u001b\[[0-9;?]*[ -/]*[@-~]/g, '').replace(/[\u0000-\u001f\u007f-\u009f]+/g, ' ')
  const line = clean.replace(/\s+/g, ' ').trim()
  return line.length > max ? `${line.slice(0, max - 1).trimEnd()}…` : line
}

function baseName(path: string): string {
  return path.slice(path.lastIndexOf('/') + 1)
}

function hostOf(url: string): string {
  try {
    return new URL(url).host
  } catch {
    return ''
  }
}

// What a tool call is about, for the row: never a full command (it may hold secrets).
export function activityOf(tool: string, input: unknown): string | undefined {
  const args = (input && typeof input === 'object' ? input : {}) as Record<string, unknown>
  const str = (key: string) => (typeof args[key] === 'string' ? (args[key] as string) : '')
  let text = ''
  if (tool === 'Bash') text = str('description') || str('command').trim().split(/\s+/)[0] || ''
  else if (tool === 'Read' || tool === 'Edit' || tool === 'Write') text = baseName(str('file_path'))
  else if (tool === 'NotebookEdit') text = baseName(str('notebook_path'))
  else if (tool === 'Grep' || tool === 'Glob') text = str('pattern')
  else if (tool === 'WebFetch') text = hostOf(str('url'))
  else if (tool === 'Agent') text = str('description')
  else if (tool === 'Skill') text = str('skill')
  return oneLine(text, MAX_ACTIVITY) || undefined
}

function withActivity(label: string, activity?: string): string {
  return activity ? `${label} · ${activity}` : label
}

// Module state: a reload starts it over (the timer is dropped with the old module).
let ticker: { cancel: () => void } | undefined

function patch($: EngineInterface, match: (a: WatchedAgent) => boolean, fn: (a: WatchedAgent) => WatchedAgent) {
  return update($, agents, list => list.map(a => (match(a) ? fn(a) : a)))
}

async function isBusy($: EngineInterface) {
  return (await read($, main)) !== null || (await read($, agents)).some(a => a.status === 'running')
}

// Animate only while something runs; the timer stops itself once all are finished.
function startTicker($: EngineInterface) {
  if (ticker) return
  ticker = $.clock.every(TICK_MS, async () => {
    if (!(await isBusy($))) {
      ticker?.cancel()
      ticker = undefined
    }
    await update($, frame, f => (f + 1) % 100_000)
  })
}

async function finish(
  $: EngineInterface,
  match: (a: WatchedAgent) => boolean,
  status: AgentRunStatus,
  tokens?: number,
) {
  const now = await $.clock.now()
  await patch($, a => a.status === 'running' && match(a), a => ({ ...a, status, endedAt: now, tokens: tokens ?? a.tokens }))
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'agent-watch', description: 'Show running and finished subagents in a pane' })
    // A reload drops the timer; pick the animation up again if work is under way.
    if (await isBusy($)) startTicker($)
    return next(e)
  })

  on('command.run', { command: 'agent-watch' }, async $ => {
    await $.ui.open({ id: PANE, title: TITLE })
    return { text: 'Agents pane opened.' }
  })

  on('agent.spawn', async ($, e, next) => {
    const started = await next(e)
    if (!started.agentId) return started

    // The first subagent of a batch shows the band again and opens the pane.
    const isFirst = !(await read($, agents)).some(a => a.status === 'running')
    if (isFirst) await update($, isBandHidden, () => false)
    const name = shortName(e.subagentType, e.name)
    const spare = isRole(name) ? undefined : (await read($, agents)).filter(a => !isRole(a.name ?? shortName(a.type))).length
    const agent: WatchedAgent = {
      name,
      spare,
      id: started.agentId,
      toolUseId: e.tool_use_id,
      description: e.description,
      type: e.subagentType,
      model: started.model,
      parentId: e.parentAgentId,
      isBackground: e.background,
      startedAt: await $.clock.now(),
      status: 'running',
      tools: 0,
    }
    await update($, agents, all => [...all.filter(a => a.id !== agent.id), agent].slice(-50))
    startTicker($)
    if (isFirst) void $.ui.open({ id: PANE, title: TITLE })
    return started
  })

  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) {
      const startedAt = await $.clock.now()
      await update($, main, () => ({ startedAt, tools: 0 }))
      startTicker($)
    }
    return next(e)
  })

  // Each model response of a subagent: the model that answered, its context fill and the cost so far.
  // turn.step streams: forward the chunks untouched and read the finished response.
  on('turn.step', async function* ($, e, next) {
    const result = yield* next(e)
    const agentId = e.agentId
    const usage = result.usage
    if (agentId && usage) {
      const model = usage.model || e.model
      const step = costOf(model, usage)
      let window: number | undefined
      try {
        window = (await $.session.usage()).context.window
      } catch {
        window = undefined
      }
      const ctxPct = contextPct(model, usage, window)
      await patch(
        $,
        a => a.id === agentId,
        a => ({
          ...a,
          liveModel: model,
          ctxPct,
          costUsd: step === undefined ? a.costUsd : (a.costUsd ?? 0) + step,
        }),
      )
    }
    return result
  })

  on('tool.call', async ($, e, next) => {
    const agentId = e.agentId
    const activity = activityOf(e.tool, e)
    if (agentId) {
      await patch($, a => a.id === agentId, a => ({ ...a, tools: a.tools + 1, lastTool: e.tool, activity }))
    } else {
      await update($, main, run => (run ? { ...run, tools: run.tools + 1, lastTool: e.tool, activity } : run))
    }
    const result = await next(e)
    // A foreground Agent call returns when its subagent is finished.
    if (e.tool === 'Agent' && e.tool_use_id) {
      const id = e.tool_use_id
      await finish($, a => a.toolUseId === id && !a.isBackground, result.isError ? 'failed' : 'done')
    }
    return result
  })

  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    const agentId = e.agentId
    if (agentId === undefined) await update($, main, () => null)
    if (agentId) {
      const status: AgentRunStatus = e.reason === 'answer' ? 'done' : e.reason === 'aborted' ? 'stopped' : 'failed'
      const usage = result.usage ?? e.usage
      const tokens = usage
        ? usage.input_tokens + usage.cache_read_input_tokens + usage.cache_creation_input_tokens + usage.output_tokens
        : undefined
      await finish($, a => a.id === agentId, status, tokens)
      // No step was seen (e.g. the mod reloaded mid-run): price the turn's total instead.
      if (usage) {
        const total = costOf(usage.model, usage)
        await patch($, a => a.id === agentId && a.costUsd === undefined, a => ({ ...a, costUsd: total }))
      }
    }
    return result
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const ui = $.ui.resolve(e)
    const { Box, Text } = ui
    // Desktop, VS Code and mobile draw pixel crabs; the terminal a short coloured text crab.
    const Svg = e.surface !== 'terminal' && 'Svg' in ui ? ui.Svg : undefined
    const crab = (who: string, spare: number | undefined, status: AgentRunStatus, tick: number, type = who) => {
      const look = lookOf(who, spare)
      return Svg ? (
        <Box flexShrink={0} marginRight={1}>
          <Svg
            source={crabSvg(look.costume, look.colour, status, tick)}
            alt={`${who} crab (${type}, ${look.costume})`}
            width={SPRITE.width}
            height={SPRITE.height}
          />
        </Box>
      ) : (
        <Text color={look.colour}>{crabText(status, tick)} </Text>
      )
    }
    const list = await read($, agents)
    const tick = await read($, frame)
    const now = await $.clock.now()
    const columns = e.props.bodyColumns || 40
    // The bar has its own line; leave room for the crab beside it.
    const barWidth = Math.min(24, Math.max(6, columns - 16))
    // Each agent takes five lines: name, progress bar, tools, model, cost.
    // The header's captain crab is as tall as a row, so keep about six rows for the header.
    const room = Math.max(1, Math.floor(((e.viewport?.rows ?? 24) - 6) / 5))
    const running = list.filter(a => a.status === 'running')
    const finished = list.filter(a => a.status !== 'running').sort((a, b) => (b.endedAt ?? 0) - (a.endedAt ?? 0))
    const shown = [...running, ...finished].slice(0, room)
    const run = await read($, main)
    const state =
      running.length > 0
        ? `${running.length} running`
        : run
          ? `${SPINNER[tick % SPINNER.length]} Main session working · ${elapsed(now - run.startedAt)}`
          : STANDBY

    // The main session is the orchestrator: its captain crab leads the pane while it works.
    const header = (
      <Box>
        {run ? crab('orchestrator', undefined, 'running', tick) : null}
        <Text dimColor>
          {state}
          {list.length === 0 ? ' · no subagents yet. They show up here as they start.' : ` · ${finished.length} finished`}
        </Text>
      </Box>
    )
    if (list.length === 0) return header

    return (
      <Box flexDirection="column">
        {header}
        {shown.map(a => {
          const pad = '  '.repeat(depth(a, list))
          const isRunning = a.status === 'running'
          const icon = isRunning ? SPINNER[tick % SPINNER.length] : ICON[a.status]
          const bar = isRunning ? scanner(barWidth, tick) : '▰'.repeat(barWidth)
          const who = a.name ?? shortName(a.type)
          const ctx = a.ctxPct === undefined ? '' : ` · ctx ${a.ctxPct}%`
          return (
            <Box key={a.id}>
              <Text>{pad}</Text>
              {crab(who, a.spare, a.status, tick, a.type)}
              <Box flexDirection="column" flexGrow={1} flexShrink={1}>
                <Box justifyContent="space-between">
                  <Text color={COLOR[a.status]} wrap="truncate-end">
                    {icon} {who} · {a.description}
                  </Text>
                  <Text dimColor tabular>
                    {' '}
                    {elapsed((a.endedAt ?? now) - a.startedAt)}
                  </Text>
                </Box>
                <Text color={isRunning ? COLOR.running : undefined} dimColor={!isRunning} wrap="truncate-end">
                  {bar}
                </Text>
                <Text dimColor wrap="truncate-end">
                  {a.tools} tools{a.lastTool ? ` · ${withActivity(a.lastTool, a.activity)}` : ''}
                </Text>
                <Text dimColor wrap="truncate-end">
                  {shortModel(a.liveModel ?? a.model)}
                  {ctx}
                  {a.isBackground ? ' · bg' : ''}
                </Text>
                <Text dimColor wrap="truncate-end">
                  {money(a.costUsd)}
                </Text>
              </Box>
            </Box>
          )
        })}
      </Box>
    )
  })

  // Another plugin's part of the band (burn-meter's usage) stays at the right end of the line;
  // the engine's own node from next(e) means nothing is beneath.
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)
    const running = (await read($, agents)).filter(a => a.status === 'running')
    const first = running[running.length - 1]
    const tick = await read($, frame)
    const run = await read($, main)
    if (!first ? !run : await read($, isBandHidden)) return next(e)

    const { Box, Button, Text } = $.ui.resolve(e)
    const below = await next(e)
    const withBelow = (line: RenderElement): RenderElement =>
      below.type === 'engine' ? (
        line
      ) : (
        <Box justifyContent="space-between">
          <Box flexShrink={1}>{line}</Box>
          <Box flexShrink={0} marginLeft={2}>
            {below}
          </Box>
        </Box>
      )

    // No subagents: a slimmer bar for the main session's own work.
    if (!first) {
      const now = await $.clock.now()
      return withBelow(
        <Text dimColor wrap="truncate-end">
          {SPINNER[tick % SPINNER.length]} {scanner(10, tick)} working · {elapsed(now - run!.startedAt)} · {run!.tools} tools
          {run!.lastTool ? ` · ${withActivity(run!.lastTool, run!.activity)}` : ''}
        </Text>,
      )
    }

    const more = running.length > 1 ? ` +${running.length - 1}` : ''
    return withBelow(
      <Box>
        <Text color="claude">
          {SPINNER[tick % SPINNER.length]} {scanner(10, tick)}{' '}
        </Text>
        <Text wrap="truncate-end">
          {running.length} agent{running.length > 1 ? 's' : ''}: {first.type} · {first.description}
          {first.activity ? ` · ${first.activity}` : ''}
          {more}{' '}
        </Text>
        <Button key="open" label="Open" onPress={() => $.ui.open({ id: PANE, title: TITLE })} />
        <Button key="hide" label="Hide" onPress={() => update($, isBandHidden, () => true)} />
      </Box>,
    )
  })
}
