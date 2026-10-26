import { expect, mock, test } from 'claude-code/testing'

import { activityOf, elapsed, scanner } from '../hooks/register'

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
  expect((await after.find({ type: 'Text', text: /opus-5-5 · 12k tok/ }))?.text).toBeDefined()
  await after.unmount()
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
