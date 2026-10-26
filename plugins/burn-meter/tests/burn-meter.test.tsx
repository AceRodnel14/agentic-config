import { expect, mock, test } from 'claude-code/testing'

import { bar, labelOf, percentOf, resetsIn, windowsOf } from '../hooks/register'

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

const LIMITS = [
  { kind: 'five_hour', percentUsed: 42, resetsAt: '2030-01-01T02:10:00Z' },
  { kind: 'seven_day', percentUsed: 7.5 },
  { kind: 'mystery', percentUsed: 150 },
]

test('labels, percent clamping, reset text and bars', () => {
  expect(labelOf('five_hour')).toBe('5-hour')
  expect(labelOf('seven_day')).toBe('Week')
  expect(labelOf('spend_limit')).toBe('spend_limit')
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

test('the pane opens at session start and shows each window', async ($, on) => {
  mock.clock(on)
  const opened: string[] = []
  on('ui.open', (_, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true } }
  })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => ({ value: { startedAt: 0, context: {}, rateLimits: LIMITS } }))

  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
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

test('with no reading the pane says so', async ($, on) => {
  mock.clock(on)
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => ({ value: { startedAt: 0, context: {}, rateLimits: [] } }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  const pane = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await pane.find({ type: 'Text', text: /No usage reading yet/ }))?.text).toBeDefined()
  await pane.unmount()
})
