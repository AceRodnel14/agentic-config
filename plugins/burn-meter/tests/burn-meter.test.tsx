import { expect, mock, test } from 'claude-code/testing'

import { bandText, bar, labelOf, percentOf, resetsIn, shortOf, windowsOf } from '../hooks/register'

const PANE = {
  plugin: 'burn-meter',
  component: 'Pane',
  requestId: 'burn-meter',
  props: {
    title: 'Burn meter',
    isFocused: false,
    bodyColumns: 40,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 20 },
    view: {},
  },
} as const

const BAND = {
  plugin: 'burn-meter',
  component: 'AbovePrompt',
  props: { hasSurvey: false, isWorking: true, maxRows: 3, bodyColumns: 80, scroll: { offset: 0, bodyRows: 3 }, view: {} },
} as const

const LIMITS = [
  { kind: 'five_hour', percentUsed: 42, resetsAt: '2030-01-01T02:10:00Z' },
  { kind: 'seven_day', percentUsed: 7.5 },
  { kind: 'mystery', percentUsed: 150 },
]

test('labels, percent clamping, reset text and bars', () => {
  expect(labelOf('five_hour')).toBe('5-hour')
  expect(labelOf('seven_day')).toBe('Week')
  expect(labelOf('spend_limit')).toBe('spend_limit')
  expect(shortOf('five_hour')).toBe('5h')
  expect(shortOf('seven_day')).toBe('1w')
  expect(bandText(windowsOf(LIMITS))).toBe('5h 42% · 1w 8% · mystery 100%')
  expect(bandText([])).toBe('')
  expect(percentOf(150)).toBe(100)
  expect(percentOf(-3)).toBe(0)
  expect(percentOf('x')).toBe(0)
  expect(percentOf(NaN)).toBe(0)
  expect(resetsIn(30_000)).toBe('<1m')
  expect(resetsIn(-5)).toBe('<1m')
  expect(resetsIn((2 * 60 + 10) * 60_000)).toBe('2h 10m')
  expect(resetsIn((3 * 24 + 4) * 3_600_000)).toBe('3d 4h')
  expect(bar(10, 50)).toBe('▰▰▰▰▰▱▱▱▱▱')
  expect(bar(4, 0)).toBe('▱▱▱▱')
  expect(bar(4, 200)).toBe('▰▰▰▰')
})

test('windowsOf skips junk and tolerates missing fields', () => {
  expect(windowsOf(undefined)).toEqual([])
  expect(windowsOf([null, 3, {}, { kind: '' }])).toEqual([])
  expect(windowsOf([{ kind: 'five_hour' }, { kind: 'x', percentUsed: 5, resetsAt: 'nope' }])).toEqual([
    { kind: 'five_hour', percent: 0, resetsAt: undefined },
    { kind: 'x', percent: 5, resetsAt: undefined },
  ])
})

test('/burn-meter opens the pane, which shows each window', async ($, on) => {
  mock.clock(on)
  const opened: string[] = []
  on('command.register', () => ({ value: { command: 'burn-meter' } }))
  on('command.run', () => ({ text: '' }))
  on('ui.open', (_, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { window: 0 }, rateLimits: LIMITS } }))

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect(opened).toEqual([])
  await $.command.run({ command: 'burn-meter', args: '' } as never)
  expect(opened).toEqual(['burn-meter'])

  const pane = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await pane.find({ type: 'Text', text: /5-hour/ }))?.text).toBeDefined()
  expect((await pane.find({ type: 'Text', text: /42%/ }))?.text).toBeDefined()
  expect((await pane.find({ type: 'Text', text: /resets in/ }))?.text).toBeDefined()
  expect((await pane.find({ type: 'Text', text: /Week/ }))?.text).toBeDefined()
  expect((await pane.find({ type: 'Text', text: /mystery/ }))?.text).toBeDefined()
  expect((await pane.find({ type: 'Text', text: /100%/ }))?.text).toBeDefined()
  await pane.unmount()
})

test('the band shows the usage alone when nothing is beneath', async ($, on) => {
  mock.clock(on)
  on('command.register', () => ({ value: { command: 'burn-meter' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { window: 0 }, rateLimits: LIMITS.slice(0, 2) } }))
  // The engine's own node: nothing beneath draws the band.
  on('ui.render', () => ({ type: 'engine', ref: 0 }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })

  for (const surface of ['terminal', 'desktop'] as const) {
    const alone = await $.ui.mount({ ...BAND, surface })
    expect((await alone.find({ type: 'Text', text: /^5h 42% · 1w 8%$/ }))?.text).toBeDefined()
    await alone.unmount()
  }
})

test('the pane opens once, on the first main turn, never at session start', async ($, on) => {
  mock.clock(on)
  const opened: string[] = []
  on('command.register', () => ({ value: { command: 'burn-meter' } }))
  on('ui.open', (_, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { window: 0 }, rateLimits: [] } }))
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect(opened).toEqual([])
  await $.turn.start({ text: 'sub', turnId: 's1', agentId: 'a1' })
  expect(opened).toEqual([])
  await $.turn.start({ text: 'hi', turnId: 't1' })
  await $.turn.start({ text: 'again', turnId: 't2' })
  expect(opened).toEqual(['burn-meter'])
})

test('beneath content (agent-watch) stays in the band beside the usage', async ($, on) => {
  mock.clock(on)
  on('command.register', () => ({ value: { command: 'burn-meter' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { window: 0 }, rateLimits: LIMITS.slice(0, 2) } }))
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>working · 0:02</Text>
  })
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const band = await $.ui.mount({ ...BAND, surface: 'desktop' })
  expect((await band.find({ type: 'Text', text: /working · 0:02/ }))?.text).toBeDefined()
  expect((await band.find({ type: 'Text', text: /5h 42% · 1w 8%/ }))?.text).toBeDefined()
  await band.unmount()
})

test('with no reading the pane says so', async ($, on) => {
  mock.clock(on)
  on('command.register', () => ({ value: { command: 'burn-meter' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { window: 0 }, rateLimits: [] } }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const pane = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await pane.find({ type: 'Text', text: /No usage reading yet/ }))?.text).toBeDefined()
  await pane.unmount()
})
