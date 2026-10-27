import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import { FINISHED_ARGV, QUESTION_ARGV, TIMEOUT_MS, argvOf, isDue, isGivenUp, parseArg } from '../hooks/register'

// Low-volume (5% amplitude) sine WAVs; the exact approved command strings.
const QUESTION = [
  'powershell.exe',
  '-NoProfile',
  '-Command',
  "$r=44100;$m=New-Object System.IO.MemoryStream;$w=New-Object System.IO.BinaryWriter($m);$w.Write((New-Object byte[] 44));foreach($n in @(@(880,120),@(1320,180))){$c=[int]($r*$n[1]/1000);for($i=0;$i -lt $c;$i++){$w.Write([int16](1638*[math]::Min(1.0,[math]::Min($i,$c-$i)/220.0)*[math]::Sin(2*[math]::PI*$n[0]*$i/$r)))}};$d=[int]$m.Length-44;$m.Position=0;$w.Write([char[]]'RIFF');$w.Write([int](36+$d));$w.Write([char[]]'WAVEfmt ');$w.Write([int]16);$w.Write([int16]1);$w.Write([int16]1);$w.Write([int]$r);$w.Write([int]($r*2));$w.Write([int16]2);$w.Write([int16]16);$w.Write([char[]]'data');$w.Write([int]$d);$m.Position=0;(New-Object System.Media.SoundPlayer($m)).PlaySync()",
]
const FINISHED = [
  'powershell.exe',
  '-NoProfile',
  '-Command',
  "$r=44100;$m=New-Object System.IO.MemoryStream;$w=New-Object System.IO.BinaryWriter($m);$w.Write((New-Object byte[] 44));foreach($n in @(@(523,140),@(659,140),@(784,320))){$c=[int]($r*$n[1]/1000);for($i=0;$i -lt $c;$i++){$w.Write([int16](1638*[math]::Min(1.0,[math]::Min($i,$c-$i)/220.0)*[math]::Sin(2*[math]::PI*$n[0]*$i/$r)))}};$d=[int]$m.Length-44;$m.Position=0;$w.Write([char[]]'RIFF');$w.Write([int](36+$d));$w.Write([char[]]'WAVEfmt ');$w.Write([int]16);$w.Write([int16]1);$w.Write([int16]1);$w.Write([int]$r);$w.Write([int]($r*2));$w.Write([int16]2);$w.Write([int16]16);$w.Write([char[]]'data');$w.Write([int]$d);$m.Position=0;(New-Object System.Media.SoundPlayer($m)).PlaySync()",
]

// Records every process.run; exitCode 0 like a reachable powershell.exe.
function setup(on: On, env: Record<string, string> = { WSL_DISTRO_NAME: 'Test' }) {
  const ran: string[][] = []
  mock.env(on, env)
  mock.store(on)
  on('command.register', () => ({ value: { command: 'chime' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('process.run', (_, e) => {
    ran.push([...e.argv])
    return { value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  return ran
}

const complete = { turnId: 't1', reason: 'answer', answer: 'done', durationMs: 1, isAborted: false } as const

test('the two commands are exactly the approved ones', () => {
  expect([...QUESTION_ARGV]).toEqual(QUESTION)
  expect([...FINISHED_ARGV]).toEqual(FINISHED)
  expect([...argvOf('question')]).toEqual(QUESTION)
  expect([...argvOf('finished')]).toEqual(FINISHED)
})

test('debounce and /chime argument parsing', () => {
  expect(isDue(-Infinity, 0)).toBe(true)
  expect(isDue(1000, 3999)).toBe(false)
  expect(isDue(1000, 4000)).toBe(true)
  expect(parseArg(' ON ')).toBe('on')
  expect(parseArg('off')).toBe('off')
  expect(parseArg('test')).toBe('test')
  expect(parseArg('rm -rf')).toBeUndefined()
  expect(parseArg(undefined)).toBeUndefined()
})

test('a question tone plays once per 3 seconds', async ($, on) => {
  const clock = mock.clock(on)
  const ran = setup(on)
  on('tool.call', () => ({ result: {} }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })

  await $.tool.call({ tool: 'AskUserQuestion', questions: [] } as never)
  await $.tool.call({ tool: 'AskUserQuestion', questions: [] } as never)
  expect(ran).toEqual([QUESTION])
  await clock.advance(3100)
  await $.tool.call({ tool: 'AskUserQuestion', questions: [] } as never)
  expect(ran).toEqual([QUESTION, QUESTION])
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect(ran.length).toBe(2)
})

test('finished plays only when the main turn ends and no subagent runs', async ($, on) => {
  mock.clock(on)
  const ran = setup(on)
  on('agent.spawn', () => ({ model: 'm', agentId: 'a1' }))
  on('turn.complete', () => ({ text: '' }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })

  await $.agent.spawn({
    tool_use_id: 'tu1',
    prompt: 'p',
    description: 'd',
    subagentType: 'Explore',
    provider: { plugin: 'engine', tier: 'core' },
    parentModel: 'm',
    background: false,
    fork: false,
  })
  await $.turn.complete({ ...complete })
  expect(ran).toEqual([])
  await $.turn.complete({ ...complete, agentId: 'a1' })
  expect(ran).toEqual([])
  await $.turn.complete({ ...complete })
  expect(ran).toEqual([FINISHED])
})

test('off silences everything, on brings it back, and /chime test plays both', async ($, on) => {
  mock.clock(on)
  const ran = setup(on)
  on('command.run', () => ({ text: '' }))
  on('turn.complete', () => ({ text: '' }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })

  await $.command.run({ command: 'chime', args: 'off' })
  await $.turn.complete({ ...complete })
  expect(ran).toEqual([])
  await $.command.run({ command: 'chime', args: 'on' })
  await $.turn.complete({ ...complete })
  expect(ran).toEqual([FINISHED])
  ran.length = 0
  await $.command.run({ command: 'chime', args: 'test' })
  expect(ran).toEqual([QUESTION, FINISHED])
})

test('outside WSL nothing runs, and a failing powershell.exe is swallowed', async ($, on) => {
  mock.clock(on)
  const ran = setup(on, {})
  on('turn.complete', () => ({ text: '' }))
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  await $.turn.complete({ ...complete })
  expect(ran).toEqual([])
})

test('a slow cold start gets time, and only repeated failures stop the tones', async ($, on) => {
  const clock = mock.clock(on)
  mock.env(on, { WSL_DISTRO_NAME: 'Test' })
  mock.store(on)
  on('command.register', () => ({ value: { command: 'chime' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('tool.call', () => ({ result: {} }))
  on('command.run', () => ({ text: '' }))
  const timeouts: (number | undefined)[] = []
  let exitCode = 1
  on('process.run', (_, e) => {
    timeouts.push(e.init?.timeoutMs)
    return { value: { exitCode, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  await $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
  expect(TIMEOUT_MS).toBeGreaterThanOrEqual(15_000)

  const ask = async () => {
    await $.tool.call({ tool: 'AskUserQuestion', questions: [] } as never)
    await clock.advance(3100)
  }
  await ask() // fails (1)
  await ask() // fails (2): still trying
  exitCode = 0
  await ask() // works: count resets
  exitCode = 1
  await ask()
  await ask()
  await ask() // third failure in a row: gives up
  await ask()
  expect(timeouts.length).toBe(6)
  exitCode = 0
  await $.command.run({ command: 'chime', args: 'on' }) // a way back
  await ask()
  expect(timeouts.length).toBe(7)
  expect(timeouts.every(t => t === TIMEOUT_MS)).toBe(true)
  expect(isGivenUp(2)).toBe(false)
  expect(isGivenUp(3)).toBe(true)
})
