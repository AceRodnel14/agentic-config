import { expect, mock, test } from 'claude-code/testing'

import { cellsOf, crabSvg, lookOf } from '../hooks/crabs'
import { contextPct, costOf, money } from '../hooks/pricing'
import { activityOf, elapsed, scanner, shortName } from '../hooks/register'

const PANE = {
  plugin: 'agent-watch',
  component: 'Pane',
  requestId: 'agent-watch',
  props: {
    title: 'Agents',
    isFocused: false,
    bodyColumns: 60,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 20 },
    view: {},
  },
} as const

const BAND = {
  plugin: 'agent-watch',
  component: 'AbovePrompt',
  props: { hasSurvey: false, isWorking: true, maxRows: 3, bodyColumns: 80, scroll: { offset: 0, bodyRows: 3 }, view: {} },
} as const

test('scanner bounces a three-cell block and elapsed reads m:ss', () => {
  expect(scanner(6, 0)).toBe('▰▰▰▱▱▱')
  expect(scanner(6, 3)).toBe('▱▱▱▰▰▰')
  expect(scanner(6, 4)).toBe('▱▱▰▰▰▱')
  expect(elapsed(83_000)).toBe('1:23')
})

test('a subagent shows while it runs, counts its tools, and finishes', async ($, on) => {
  const clock = mock.clock(on)
  // The engine's own node: nothing beneath draws the band.
  on('ui.render', { component: 'AbovePrompt' }, () => ({ type: 'engine', ref: 0 }))
  on('command.register', () => ({ value: { command: 'agent-watch' } }))
  const opened: string[] = []
  on('ui.open', (_, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('agent.spawn', () => ({ model: 'claude-opus-5-5', agentId: 'a1' }))
  on('tool.call', () => ({ result: {} }))
  on('turn.complete', () => ({
    text: '',
    usage: {
      model: 'claude-opus-5-5',
      input_tokens: 200,
      output_tokens: 300,
      cache_read_input_tokens: 10_000,
      cache_creation_input_tokens: 1_500,
    },
  }))

  // Starting, resuming or reloading a session leaves the pane closed.
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect(opened).toEqual([])
  await $.agent.spawn({
    tool_use_id: 'tu1',
    prompt: 'look around',
    description: 'find auth handlers',
    subagentType: 'Explore',
    provider: { plugin: 'engine', tier: 'core' },
    parentModel: 'claude-opus-5-5',
    background: false,
    fork: false,
  })
  expect(opened).toEqual(['agent-watch'])
  await $.tool.call({ tool: 'Bash', command: 'grep -r auth .', description: 'Run tests', agentId: 'a1' })
  await clock.advance(450)

  for (const surface of ['terminal', 'desktop'] as const) {
    const pane = await $.ui.mount({ ...PANE, surface })
    expect((await pane.find({ type: 'Text', text: /Explore · find auth handlers/ }))?.text).toBeDefined()
    expect((await pane.find({ type: 'Text', text: /1 tools · Bash · Run tests/ }))?.text).toBeDefined()
    await pane.unmount()
  }

  const band = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await band.find({ type: 'Text', text: /1 agent: Explore/ }))?.text).toBeDefined()
  await band.unmount()

  await $.turn.complete({ agentId: 'a1', turnId: 't1', reason: 'answer', answer: 'done', durationMs: 450, isAborted: false })

  const after = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await after.find({ type: 'Text', text: /✓ Explore/ }))?.text).toBeDefined()
  expect((await after.find({ type: 'Text', text: /◌ Standby · 1 finished/ }))?.text).toBeDefined()
  // 200×4 + 300×20 + 10k×0.2 + 1.5k×4×1.25 = 16,300 µ$ on Opus 5.5.
  expect((await after.find({ type: 'Text', text: /^opus-5-5$/ }))?.text).toBeDefined()
  expect((await after.find({ type: 'Text', text: /^≈ \$0\.02 est\.$/ }))?.text).toBeDefined()
  await after.unmount()
})

test('a teammate shows its short name, crab, live model, context and cost', async ($, on) => {
  mock.clock(on)
  on('command.register', () => ({ value: { command: 'agent-watch' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { window: 1_000_000 }, rateLimits: [] } }))
  on('agent.spawn', () => ({ model: 'sonnet', agentId: 'q1' }))
  on('turn.step', async function* () {
    return {
      turnId: 't1',
      index: 0,
      answer: '',
      toolUses: [],
      stopReason: 'end_turn',
      usage: {
        model: 'claude-sonnet-5-5',
        input_tokens: 10_000,
        output_tokens: 2_000,
        cache_read_input_tokens: 240_000,
        cache_creation_input_tokens: 0,
      },
    }
  })

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.agent.spawn({
    tool_use_id: 'tu2',
    prompt: 'test it',
    description: 'smoke test',
    subagentType: 'platform-std:qa',
    name: 'qa',
    provider: { plugin: 'platform-std', tier: 'user' },
    parentModel: 'claude-opus-5-5',
    background: true,
    fork: false,
  })
  for await (const _ of $.turn.step({ turnId: 't1', index: 0, model: 'sonnet', messageCount: 3, agentId: 'q1' })) {
    // drain
  }

  const desktop = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await desktop.find({ type: 'Text', text: /qa · smoke test/ }))?.text).toBeDefined()
  expect(await desktop.find({ type: 'Text', text: /platform-std:qa/ })).toBeFalsy()
  // 10k×2 + 2k×10 + 240k×0.2 = 88,000 µ$; context 250k of 1M.
  expect((await desktop.find({ type: 'Text', text: /^sonnet-5-5 · ctx 25% · bg$/ }))?.text).toBeDefined()
  expect((await desktop.find({ type: 'Text', text: /^≈ \$0\.09 est\.$/ }))?.text).toBeDefined()
  expect(await desktop.find({ type: 'Svg' })).toBeTruthy()
  await desktop.unmount()

  const terminal = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await terminal.find({ type: 'Svg' })).toBeFalsy()
  expect((await terminal.find({ type: 'Text', text: /\(°,°\)/ }))?.text).toBeDefined()
  await terminal.unmount()
})

test('shortName, prices and crab looks', () => {
  expect(shortName('platform-std:reviewer')).toBe('reviewer')
  expect(shortName('Explore')).toBe('Explore')
  expect(shortName('platform-std:qa', 'qa')).toBe('qa')
  expect(costOf('claude-mystery-9', { input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 })).toBeUndefined()
  expect(money(undefined)).toBe('≈ ? est.')
  expect(money(0.001)).toBe('≈ <$0.01 est.')
  const u = { input_tokens: 150_000, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
  // Haiku 5.5 above 100K prompt tokens: $0.50 per MTok input.
  expect(Math.round((costOf('claude-haiku-5-5', u) ?? 0) * 1e6)).toBe(75_000)
  expect(contextPct('claude-haiku-4-5', u)).toBe(75)
  // The subagent model's own window wins over the main session's; the session's is the fallback.
  expect(contextPct('claude-sonnet-5-5', u, 200_000)).toBe(15)
  expect(contextPct('claude-mystery-9', u, 200_000)).toBe(75)
  const one = { input_tokens: 1_000_000, output_tokens: 0, cache_read_input_tokens: 1_000_000, cache_creation_input_tokens: 0 }
  // Fable 5 (not 5.1): $10 input, $1 cache read per MTok.
  expect(costOf('claude-fable-5', one)).toBe(11)
  expect(costOf('claude-fable-5-1', one)).toBe(10.25)
  expect(lookOf('reviewer').costume).toBe('detective')
  expect(lookOf('orchestrator').costume).toBe('captain')
  const spares = [0, 1, 2, 3, 4, 5, 6].map(i => lookOf('Explore', i).colour)
  expect(spares[6]).toBe(spares[0])
  expect(new Set(spares.slice(0, 6)).size).toBe(6)
  for (const c of spares) expect(c).not.toMatch(/^#(8|9|a)\1/i)
  expect(cellsOf('plain', '#ff0000', 'running', 0).length).toBeGreaterThan(40)
  expect(crabSvg('captain', '#22b8cf', 'done', 0)).toContain('#f8f9fa')
})

test('the main session shows a working bar and the pane stays closed', async ($, on) => {
  const clock = mock.clock(on)
  const opened: string[] = []
  on('command.register', () => ({ value: { command: 'agent-watch' } }))
  on('ui.open', (_, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('tool.call', () => ({ result: {} }))
  on('turn.complete', () => ({ text: '' }))
  // Stands for the engine's own drawing when the band has nothing to show.
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>engine</Text>
  })

  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  const idle = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await idle.find({ type: 'Text', text: /◌ Standby · no subagents yet/ }))?.text).toBeDefined()
  await idle.unmount()

  await $.turn.start({ text: 'fix it', turnId: 'm1' })
  await $.tool.call({ tool: 'Read', file_path: '/a' })
  await clock.advance(2_000)

  const band = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await band.find({ type: 'Text', text: /working · 0:02 · 1 tools · Read/ }))?.text).toBeDefined()
  // What is beneath (burn-meter's usage) stays beside the working line.
  expect((await band.find({ type: 'Text', text: /^engine$/ }))?.text).toBeDefined()
  await band.unmount()
  const pane = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await pane.find({ type: 'Text', text: /Main session working · 0:02/ }))?.text).toBeDefined()
  await pane.unmount()

  await $.turn.complete({ turnId: 'm1', reason: 'answer', answer: 'ok', durationMs: 2_000, isAborted: false })
  const after = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await after.find({ type: 'Text', text: /working/ })).toBeUndefined()
  await after.unmount()
  expect(opened).toEqual([])
})

test('activityOf says what a tool call is about, without secrets', () => {
  expect(activityOf('Bash', { command: 'npm test', description: 'Run tests' })).toBe('Run tests')
  expect(activityOf('Bash', { command: 'curl -H "Authorization: x" https://a.b' })).toBe('curl')
  expect(activityOf('Bash', { command: '  ' })).toBeUndefined()
  expect(activityOf('Read', { file_path: '/a/b/main.go' })).toBe('main.go')
  expect(activityOf('Edit', { file_path: 'x.ts' })).toBe('x.ts')
  expect(activityOf('Write', { file_path: '/a/README.md' })).toBe('README.md')
  expect(activityOf('NotebookEdit', { notebook_path: '/n/a.ipynb' })).toBe('a.ipynb')
  expect(activityOf('Grep', { pattern: 'TODO' })).toBe('TODO')
  expect(activityOf('Glob', { pattern: '**/*.ts' })).toBe('**/*.ts')
  expect(activityOf('WebFetch', { url: 'https://example.com:8080/x?k=1' })).toBe('example.com:8080')
  expect(activityOf('WebFetch', { url: 'not a url' })).toBeUndefined()
  expect(activityOf('Agent', { description: 'Find usages' })).toBe('Find usages')
  expect(activityOf('Skill', { skill: 'release' })).toBe('release')
  expect(activityOf('Mystery', { command: 'x' })).toBeUndefined()
  expect(activityOf('Bash', null)).toBeUndefined()
})

test('activityOf keeps one short line', () => {
  expect(activityOf('Agent', { description: 'a\nb\u001b[31m c' })).toBe('a b c')
  expect(activityOf('Agent', { description: 'x'.repeat(100) })).toBe(`${'x'.repeat(59)}…`)
})
