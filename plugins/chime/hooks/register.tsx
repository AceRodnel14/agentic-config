import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

const running = atom({ plugin: 'chime', key: 'running' } as const, [])
const lastQuestionAt = atom({ plugin: 'chime', key: 'lastQuestionAt' } as const, -Infinity)

const DEBOUNCE_MS = 3000
// A cold powershell.exe takes ~5 s to start and build the tone (measured 4.9 s cold, 1.5 s
// warm), so the old 5 s limit killed it and silenced the session. Give it room, and stop
// trying only after several failures in a row. Runs may overlap (3 s debounce vs 20 s
// limit); that is fine, as only the two fixed tone commands ever run.
export const TIMEOUT_MS = 20_000
export const MAX_FAILURES = 3
const STORE_KEY = 'isOn'

// ===== The only two commands this mod may run (fixed, no input ever goes into them) =====

// [console]::Beep has no volume, so each tone is a sine WAV built in memory at 5% amplitude
// (1638 of 32767, "low") and played with SoundPlayer. `notes` is a fixed @(Hz,ms) list.
function lowTone(notes: string): string {
  return (
    '$r=44100;$m=New-Object System.IO.MemoryStream;$w=New-Object System.IO.BinaryWriter($m);' +
    '$w.Write((New-Object byte[] 44));' +
    `foreach($n in @(${notes})){$c=[int]($r*$n[1]/1000);for($i=0;$i -lt $c;$i++){` +
    '$w.Write([int16](1638*[math]::Min(1.0,[math]::Min($i,$c-$i)/220.0)*[math]::Sin(2*[math]::PI*$n[0]*$i/$r)))}};' +
    '$d=[int]$m.Length-44;$m.Position=0;' +
    "$w.Write([char[]]'RIFF');$w.Write([int](36+$d));$w.Write([char[]]'WAVEfmt ');$w.Write([int]16);" +
    '$w.Write([int16]1);$w.Write([int16]1);$w.Write([int]$r);$w.Write([int]($r*2));$w.Write([int16]2);$w.Write([int16]16);' +
    "$w.Write([char[]]'data');$w.Write([int]$d);$m.Position=0;(New-Object System.Media.SoundPlayer($m)).PlaySync()"
  )
}

export const QUESTION_ARGV = [
  'powershell.exe',
  '-NoProfile',
  '-Command',
  lowTone('@(880,120),@(1320,180)'),
] as const

export const FINISHED_ARGV = [
  'powershell.exe',
  '-NoProfile',
  '-Command',
  lowTone('@(523,140),@(659,140),@(784,320)'),
] as const

export type Tone = 'question' | 'finished'

export function argvOf(tone: Tone): readonly string[] {
  return tone === 'question' ? QUESTION_ARGV : FINISHED_ARGV
}

// ===== Helpers =====

// At most one question tone per DEBOUNCE_MS.
export function isDue(last: number, now: number): boolean {
  return now - last >= DEBOUNCE_MS
}

export function parseArg(args: unknown): 'on' | 'off' | 'test' | undefined {
  const word = typeof args === 'string' ? args.trim().toLowerCase() : ''
  return word === 'on' || word === 'off' || word === 'test' ? word : undefined
}

// ===== Playing =====

// Module state: failed runs in a row; at MAX_FAILURES nothing is tried again this session.
let failures = 0

export function isGivenUp(count: number): boolean {
  return count >= MAX_FAILURES
}

// Only under WSL (interop), and never throws or waits: failures are swallowed.
async function play($: EngineInterface, tone: Tone): Promise<void> {
  try {
    if (isGivenUp(failures)) return
    const inWsl = (await $.env.get('WSL_DISTRO_NAME')) ?? (await $.env.get('WSL_INTEROP'))
    if (!inWsl) return
    void $.process
      .run([...argvOf(tone)], { timeoutMs: TIMEOUT_MS })
      .then(run => {
        failures = run.exitCode === 0 ? 0 : failures + 1
      })
      .catch(() => {
        failures += 1
      })
  } catch {
    // A tone is never worth failing a hook for.
  }
}

async function isOn($: EngineInterface): Promise<boolean> {
  return (await $.store.get(STORE_KEY).catch(() => undefined)) !== false
}

async function question($: EngineInterface): Promise<void> {
  try {
    if (!(await isOn($))) return
    const now = await $.clock.now()
    if (!isDue(await read($, lastQuestionAt), now)) return
    await update($, lastQuestionAt, () => now)
    await play($, 'question')
  } catch {
    // Swallowed on purpose.
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'chime', description: 'Question and finished tones on the Windows host: on, off or test' })
    failures = 0
    return next(e)
  })

  on('command.run', { command: 'chime' }, async ($, e) => {
    const arg = parseArg((e as { args?: unknown }).args)
    if (arg === 'test' || arg === 'on') failures = 0 // a way back after giving up
    if (arg === 'test') {
      await play($, 'question')
      await play($, 'finished')
      return { text: 'Chime test played (needs WSL with powershell.exe reachable).' }
    }
    if (arg) {
      await $.store.set(STORE_KEY, arg === 'on')
      return { text: `Chime ${arg}.` }
    }
    return { text: `Chime is ${(await isOn($)) ? 'on' : 'off'}. Use /chime on, off or test.` }
  })

  on('agent.spawn', async ($, e, next) => {
    const started = await next(e)
    const id = started.agentId
    if (id) await update($, running, list => [...list.filter(one => one !== id), id].slice(-50))
    return started
  })

  on('tool.call', async ($, e, next) => {
    if (e.tool === 'AskUserQuestion') await question($)
    return next(e)
  })

  // The permission dialog opening (classic PermissionRequest), not a tool.check ask: modes
  // and rules may still settle an ask without a dialog.
  on('classic.PermissionRequest', async ($, e, next) => {
    await question($)
    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    const agentId = e.agentId
    if (agentId) {
      await update($, running, list => list.filter(one => one !== agentId))
      return result
    }
    if ((await read($, running)).length === 0 && (await isOn($))) await play($, 'finished')
    return result
  })
}
