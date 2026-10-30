import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import { byFolder, classify, createdBy, describeImpact, expandHome, findDeletions, isOnlyDeletes, isPersonPrompt, isTrusted, joinPath, oneLine, outsideReason, referenceTerms, summary, tempReason, TRUST_ASK_NOTE, TRUST_IDLE_MS, TRUST_REASON, trustNoteText, unlistedReason, whyOf } from '../hooks/register'

const PANE = {
  plugin: 'change-scope',
  component: 'Pane',
  requestId: 'change-scope',
  props: {
    title: 'Changes',
    isFocused: false,
    bodyColumns: 60,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 20 },
    view: {},
  },
} as const

// A tiny fake repo at /repo for $.process.run: git answers by subcommand.
const GIT: Record<string, string> = {
  'rev-parse --show-toplevel': '/repo\n',
  'rev-parse --abbrev-ref HEAD': 'ai/x\n',
  'rev-parse --abbrev-ref origin/HEAD': 'origin/main\n',
  'merge-base HEAD origin/main': 'abc123\n',
  'rev-parse --verify -q HEAD': 'def456\n',
  'diff --name-only --no-renames HEAD': 'web/src/api.ts\n',
  'diff --name-status --no-renames abc123': 'A\tweb/src/api.ts\nM\tREADME.md\nD\told.go\n',
  'diff --numstat --no-renames abc123': '12\t0\tweb/src/api.ts\n3\t1\tREADME.md\n0\t9\told.go\n',
  'ls-files --others --exclude-standard': 'notes.txt\n',
  'ls-files -co --exclude-standard -- web/src/api.ts': 'web/src/api.ts\n',
  'grep -l -I -F -e api.ts -e web/src/api -e /api\' -e /api"': 'web/src/App.tsx\nweb/src/api.ts\n',
}

// realpath answers: paths listed here are symlinks, a missing path fails like the real one.
function fakeGit(on: On, links: Record<string, string> = {}, missing: string[] = [], present: string[] = []) {
  mock.env(on, { HOME: '/home/me', TMPDIR: '/var/scratch' })
  on('session.cwd', () => ({ value: '/repo' }))
  on('process.run', (_, e) => {
    if (e.argv[0] === 'test') {
      const here = present.includes(e.argv[3] ?? '') && e.argv[1] === '-e'
      return { value: { exitCode: here ? 0 : 1, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
    }
    if (e.argv[0] === 'realpath') {
      const path = e.argv[2] ?? ''
      const real = links[path] ?? path
      const isMissing = missing.some(m => m === '/' || path === m || path.startsWith(`${m}/`))
      return { value: { exitCode: isMissing ? 1 : 0, stdout: isMissing ? '' : `${real}\n`, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
    }
    const key = e.argv.slice(3).join(' ')
    const stdout = GIT[key]
    const exitCode = stdout === undefined ? 1 : 0
    return { value: { exitCode, stdout: stdout ?? '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
}

// A fake tool.call that really "creates" what mkdir, git clone, mktemp and Write name, so
// the after-call existence check sees it. `isFailing` makes every call create nothing.
function makes(on: On, present: string[], isFailing = false) {
  const add = (path: string) => {
    const parts = path.split('/').filter(Boolean)
    for (let i = 1; i <= parts.length; i++) present.push(`/${parts.slice(0, i).join('/')}`)
  }
  on('tool.call', (_, e) => {
    const command = e.tool === 'Bash' ? String(e.command) : ''
    const isMktemp = command.startsWith('mktemp')
    if (!isFailing) {
      if (e.tool === 'Write') add(String(e.file_path))
      if (isMktemp) add('/tmp/mk.1')
      for (const word of command.split(/\s+/)) if (word.startsWith('/') && /^(mkdir|git)/.test(command)) add(word)
    }
    return { result: { stdout: isMktemp && !isFailing ? '/tmp/mk.1\n' : '' } }
  })
}

test('finds deletions in Bash commands, following cd and git -C', () => {
  expect(findDeletions('ls -la && git status')).toEqual([])
  expect(findDeletions('rm -rf build "my file.txt"')).toEqual([{ verb: 'rm', targets: ['build', 'my file.txt'] }])
  expect(findDeletions('cd web && sudo rm -f -- src/a.ts')).toEqual([{ verb: 'rm', targets: ['web/src/a.ts'] }])
  expect(findDeletions('git -C sub rm --cached x.go')).toEqual([{ verb: 'git rm', targets: ['sub/x.go'] }])
  expect(findDeletions('git clean -fd')[0]?.verb).toBe('git clean')
  expect(findDeletions('git clean -n')).toEqual([])
  expect(findDeletions('find dist -name "*.map" -delete')[0]?.targets).toEqual(['dist'])
  expect(findDeletions('find . -type f -exec rm {} +')[0]?.verb).toBe('find')
  expect(findDeletions('ls | xargs rm')[0]?.verb).toBe('xargs rm')
  expect(findDeletions('echo "rm -rf /"')).toEqual([])
})

test('path helpers and reference terms', () => {
  expect(joinPath('a/b', '../c', './d')).toBe('a/c/d')
  expect(joinPath('/repo', 'x/../y')).toBe('/repo/y')
  expect(byFolder(['README.md', 'a/b/x.go', 'a/b/y.go'])).toBe('./: README.md; a/b/: x.go, y.go')
  expect(referenceTerms('internal/server', true)).toEqual(['internal/server'])
  expect(referenceTerms('web', true)).toEqual(['web/'])
  expect(referenceTerms('pkg/util.py', false)).toContain('from util import')
})

test('a deletion always asks, listing what may depend on it', async ($, on) => {
  fakeGit(on)
  on('tool.check', () => ({ decision: 'allow' }))

  const quiet = await $.tool.check({ tool: 'Bash', input: { command: 'ls' } })
  expect(quiet.decision).toBe('allow')

  const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'rm web/src/api.ts' } })
  expect(verdict.decision).toBe('ask')
  expect(verdict.reason).toContain('Why: not given.')
  expect(verdict.reason).toContain('deletes 1 file(s): web/src/: api.ts')
  expect(verdict.reason).toContain('May be affected (they mention it): web/src/: App.tsx')
  expect(verdict.reason).toContain('OK to delete?')
})

test('the ask leads with the agent\'s description', async ($, on) => {
  fakeGit(on)
  on('tool.check', () => ({ decision: 'allow' }))
  const input = { command: 'rm web/src/api.ts', description: 'Remove the old\napi client' }
  const verdict = await $.tool.check({ tool: 'Bash', input })
  expect(verdict.reason?.startsWith("Why (agent's description): Remove the old api client. Blast radius")).toBe(true)
})

test('why is one clean line, capped, or not given', () => {
  const impact = { deleted: ['x'], outside: [], mentions: [], samePackage: [] }
  const del = [{ verb: 'rm', targets: ['x'] }]
  expect(describeImpact(del, impact, 'clean up')).toContain("Why (agent's description): clean up. Blast")
  expect(describeImpact(del, impact, '   ')).toContain('Why: not given.')
  expect(oneLine('a\u001b[31mred\u001b[0m\r\nb\u0007\tc', 50)).toBe('ared b c')
  expect(oneLine('x'.repeat(200), 120)).toBe(`${'x'.repeat(119)}…`)
  expect(whyOf({ description: 7 })).toBeUndefined()
  expect(whyOf(null)).toBeUndefined()
  expect(whyOf({ description: ' tidy ' })).toBe('tidy')
  expect(unlistedReason('tidy')).toContain("Why (agent's description): tidy. Blast radius")
  expect(unlistedReason()).toContain('Why: not given.')
})

test('when git throws, the ask still carries the why', async ($, on) => {
  on('session.cwd', () => ({ value: '/repo' }))
  on('process.run', () => {
    throw new Error('git broke')
  })
  on('tool.check', () => ({ decision: 'allow' }))
  const input = { command: 'rm web/src/api.ts', description: 'tidy' }
  const verdict = await $.tool.check({ tool: 'Bash', input })
  expect(verdict.decision).toBe('ask')
  expect(verdict.reason).toContain("Why (agent's description): tidy.")
  expect(verdict.reason).toContain('could not list them')
})

test('a deny beneath stays a deny', async ($, on) => {
  fakeGit(on)
  on('tool.check', () => ({ decision: 'deny', reason: 'rule' }))
  const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'rm web/src/api.ts' } })
  expect(verdict.decision).toBe('deny')
})

test('describeImpact without references says so', () => {
  const text = describeImpact([{ verb: 'rm', targets: ['x'] }], { deleted: ['x'], outside: [], mentions: [], samePackage: [] })
  expect(text).toBe('Why: not given. Blast radius (rm): deletes 1 file(s): ./: x. No other file mentions it. OK to delete?')
})

test('/changes groups files by folder in the pane and the summary', async ($, on) => {
  fakeGit(on)
  on('command.register', () => ({ value: { command: 'changes' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('command.run', () => ({ text: '' }))

  await $.session.start({ cwd: '/repo', surface: 'desktop', isInteractive: true })
  const ran = await $.command.run({
    command: 'changes',
    args: '',
    origin: { kind: 'composer' },
    presentation: { isFullscreen: false, columns: 80 },
  })
  expect(ran.text).toContain('ai/x vs origin/main: 4 file(s) in 2 folder(s)')
  expect(ran.text).toContain('web/src/\n  A api.ts +12 −0 ●')

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })
    expect((await ui.find({ type: 'Text', text: /^web\/src\/$/ }))?.text).toBe('web/src/')
    expect(await ui.find({ type: 'Text', text: /notes\.txt/ })).toBeTruthy()
    await ui.unmount()
  }
})

test('summary of an empty or missing change set', () => {
  expect(summary(null)).toBe('Not a git repository.')
  expect(summary({ branch: 'main', base: 'uncommitted', files: [] })).toBe('main: no changes vs uncommitted.')
})

// ===== Where a deletion may happen =====

const TEMPS = ['/tmp', '/var/scratch/']
const HOME = '/home/me'
const MADE = ['/tmp/x', '/tmp/a', '/tmp/b', '/tmp/build', '/var/scratch/y']
const level = (...targets: string[]) => classify('/repo', TEMPS, targets, HOME, MADE)

test('classify: created temp paths pass, the working directory asks, the rest is denied', () => {
  expect(level('/tmp/x', '/tmp/a/b', '/var/scratch/y').level).toBe('allow')
  expect(level('/tmp/other').level).toBe('ask')
  expect(level('/tmp/other').notCreated).toEqual(['/tmp/other'])
  expect(level('/tmp/xy').level).toBe('ask')
  expect(classify('/repo', TEMPS, ['/tmp/x'], HOME).level).toBe('ask')
  expect(level('web/src/a.ts', 'build').level).toBe('ask')
  expect(level('/etc/passwd').level).toBe('deny')
  expect(level('/etc/passwd').outside).toEqual(['/etc/passwd'])
  expect(level('../other').level).toBe('deny')
  expect(level('/tmp/x', 'build').level).toBe('ask')
  expect(level('/tmp/x', 'build', '/etc/y').level).toBe('deny')
  expect(level().level).toBe('allow')
})

test('classify: the prefix match needs a slash, and .. is normalised first', () => {
  expect(level('/tmpfoo/x').level).toBe('deny')
  expect(level('/tmp/../etc/x').level).toBe('deny')
  expect(level('/tmp/a/../../etc').level).toBe('deny')
  expect(level('/repo/../etc').level).toBe('deny')
  expect(level('/repo2/x').level).toBe('deny')
  expect(level('/repo/web/../src').level).toBe('ask')
  expect(level('/tmp/a/../b').level).toBe('allow')
})

test('classify: never allow /, home, a temp dir itself, a parent of cwd', () => {
  expect(level('/').level).toBe('deny')
  expect(level('/tmp').level).toBe('deny')
  expect(level('/tmp/').level).toBe('deny')
  expect(level('/var/scratch').level).toBe('deny')
  expect(level('/home/me').level).toBe('deny')
  expect(level('~').level).toBe('deny')
  expect(level('/').outside).toEqual(['/'])
  expect(classify('/tmp/a/b', TEMPS, ['/tmp/a'], HOME).level).toBe('deny')
  expect(classify('/tmp/a/b', TEMPS, ['/tmp/a/b/c'], HOME, ['/tmp/a/b']).level).toBe('allow')
  expect(classify('/home/me', TEMPS, ['/home/me'], HOME).level).toBe('deny')
})

test('classify: the working directory itself asks', () => {
  expect(level('').level).toBe('ask')
  expect(level('/repo').level).toBe('ask')
  expect(level('/repo/').level).toBe('ask')
})

test('classify: ~ is home, ~user is denied', () => {
  expect(expandHome('~/x', HOME)).toBe('/home/me/x')
  expect(expandHome('~', '')).toBe('~')
  expect(level('~/x').level).toBe('deny')
  expect(classify('/home/me/proj', TEMPS, ['~/proj/x'], HOME).level).toBe('ask')
  expect(level('~root/x').level).toBe('deny')
  expect(classify('/repo', TEMPS, ['~/x'], '').level).toBe('ask')
})

test('classify: globs and variables', () => {
  expect(level('build/*').level).toBe('ask')
  expect(level('build/*').unresolved).toEqual(['build/*'])
  expect(level('*.o').level).toBe('ask')
  expect(level('build/$X').level).toBe('ask')
  expect(level('build/out$X').level).toBe('ask')
  expect(level('/tmp/*.log').level).toBe('deny')
  expect(level('/tmp/*').level).toBe('deny')
  expect(level('/tmp/*').temp).toEqual(['/tmp/*'])
  expect(level('/tmp/*/x').level).toBe('deny')
  expect(level('/var/scratch/*').level).toBe('deny')
  expect(level('/tmp/build/*.log').level).toBe('allow')
  expect(level('/tmp/run1/*.log').level).toBe('ask')
  expect(level('/tmp/build/$X').level).toBe('ask')
  expect(level('/tmp/$X').level).toBe('ask')
  expect(level('/etc/*').level).toBe('deny')
  expect(level('/*').level).toBe('deny')
  expect(level('/tmp/../*').level).toBe('deny')
  expect(level('$DIR').level).toBe('deny')
  expect(level('$DIR/x').level).toBe('deny')
  expect(level('$(pwd)/../x').level).toBe('deny')
  expect(level('`pwd`/x').level).toBe('deny')
  expect(level('?/build').level).toBe('ask')
  expect(level('?/build').unresolved).toEqual(['?/build'])
  expect(classify('/tmp/a/b', TEMPS, ['/tmp/a/*'], HOME).level).toBe('deny')
})

test('findDeletions: cd rules', () => {
  expect(findDeletions('cd && rm x')[0]?.targets).toEqual(['~/x'])
  expect(findDeletions('cd ~/p && rm x')[0]?.targets).toEqual(['~/p/x'])
  expect(findDeletions('cd - && rm x')[0]?.targets).toEqual(['?/x'])
  expect(findDeletions('cd "$X" && rm x')[0]?.targets).toEqual(['?/x'])
  expect(findDeletions('pushd web && rm x')[0]?.targets).toEqual(['?/x'])
  expect(findDeletions('(cd web && rm x); rm y')[1]?.targets).toEqual(['?/y'])
  expect(findDeletions('cd - && rm /etc/x')[0]?.targets).toEqual(['/etc/x'])
  expect(findDeletions('rm $DIR/x')[0]?.targets).toEqual(['$DIR/x'])
  expect(findDeletions('xargs rm')[0]?.isUnresolved).toBe(true)
})

test('createdBy: what a Write, mkdir, git clone or lone mktemp made under temp', () => {
  const tmp = ['/tmp', '/var/scratch']
  expect(createdBy('Write', { file_path: '/tmp/a.txt' }, '', tmp)).toEqual(['/tmp/a.txt'])
  expect(createdBy('Write', { file_path: '/repo/a.txt' }, '', tmp)).toEqual([])
  expect(createdBy('Bash', { command: 'mkdir -p -m 755 /tmp/a/b /repo/c web' }, '', tmp)).toEqual(['/tmp/a/b'])
  expect(createdBy('Bash', { command: 'git clone https://x.test/r.git /tmp/r' }, '', tmp)).toEqual(['/tmp/r'])
  expect(createdBy('Bash', { command: 'mktemp -d' }, '/tmp/tmp.Ab12\n', tmp)).toEqual(['/tmp/tmp.Ab12'])
  expect(createdBy('Bash', { command: 'mktemp -u' }, '/tmp/tmp.Zz\n', tmp)).toEqual([])
  expect(createdBy('Bash', { command: 'mktemp --dry-run -d' }, '/tmp/tmp.Zz\n', tmp)).toEqual([])
  expect(createdBy('Bash', { command: 'mktemp -d; ls /tmp' }, '/tmp/other\n', tmp)).toEqual([])
  expect(createdBy('Bash', { command: 'mktemp' }, '/etc/passwd\n', tmp)).toEqual([])
  expect(createdBy('Bash', { command: 'mkdir /tmp/../etc/x' }, '', tmp)).toEqual([])
  expect(createdBy('Bash', { command: 'mkdir /tmp' }, '', tmp)).toEqual([])
  expect(createdBy('Read', { file_path: '/tmp/a' }, '', tmp)).toEqual([])
  expect(createdBy('Bash', null, '', tmp)).toEqual([])
})

test('tool.check: this session\'s temp paths pass, others ask, globs deny, outside denies', async ($, on) => {
  const present: string[] = []
  fakeGit(on, {}, [], present)
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('tool.check', () => ({ decision: 'allow' }))
  makes(on, present)
  await $.tool.call({ tool: 'Bash', command: 'mkdir -p /tmp/build' })
  await $.tool.call({ tool: 'Bash', command: 'mktemp -d' })
  await $.tool.call({ tool: 'Write', file_path: '/var/scratch/w.txt', content: 'x' })
  const check = (command: string) => $.tool.check({ tool: 'Bash', input: { command, description: 'tidy' } })

  expect((await check('rm -rf /tmp/build')).decision).toBe('allow')
  expect((await check('rm -rf /tmp/build/sub /tmp/mk.1 /var/scratch/w.txt')).decision).toBe('allow')
  const foreign = await check('rm -rf /tmp/sibling')
  expect(foreign.decision).toBe('ask')
  expect(foreign.reason).toContain("Why (agent's description): tidy.")
  expect(foreign.reason).toContain('Not created by this session: /tmp/sibling.')
  expect((await check('rm -rf /tmp/build /tmp/sibling')).decision).toBe('ask')
  const glob = await check('rm -rf /tmp/*')
  expect(glob.decision).toBe('deny')
  expect(glob.reason).toBe(tempReason(['/tmp/*']))
  expect((await check('rm -rf /tmp/*.log')).decision).toBe('deny')
  expect((await check('rm -rf /tmp/build/*')).decision).toBe('allow')
  const outside = await check('rm -rf /etc/hosts')
  expect(outside.decision).toBe('deny')
  expect(outside.reason).toBe(outsideReason(['/etc/hosts']))
  expect((await check('rm -rf /tmp')).decision).toBe('deny')
  expect((await check('rm -rf /tmp/../etc/x')).decision).toBe('deny')
  expect((await check('rm -rf $DIR')).decision).toBe('deny')
  expect((await check('rm /tmp/build /etc/y')).decision).toBe('deny')
  const inside = await check('rm /tmp/build web/src/api.ts')
  expect(inside.decision).toBe('ask')
  expect(inside.reason).toContain("Why (agent's description): tidy.")
  expect((await check('ls | xargs rm')).decision).toBe('ask')
  expect((await check('rm build/*')).decision).toBe('ask')
})

test('tool.check: a symlink is judged by where it points', async ($, on) => {
  const present: string[] = []
  fakeGit(on, { '/repo/link': '/etc', '/repo/link/passwd': '/etc/passwd', '/tmp/to-repo': '/repo/src' }, [], present)
  on('tool.check', () => ({ decision: 'allow' }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  makes(on, present)
  await $.tool.call({ tool: 'Bash', command: 'mkdir /tmp/to-repo /tmp/plain' })
  const check = (command: string) => $.tool.check({ tool: 'Bash', input: { command } })
  expect((await check('rm link/passwd')).decision).toBe('deny')
  expect((await check('rm /tmp/to-repo')).decision).toBe('ask')
  expect((await check('rm /tmp/plain')).decision).toBe('allow')
})

test('tool.check: a failing realpath asks, never allows', async ($, on) => {
  fakeGit(on, {}, ['/'])
  on('tool.check', () => ({ decision: 'allow' }))
  const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'rm /tmp/x' } })
  expect(verdict.decision).toBe('ask')
})

test('tool.check: only what did not exist before counts as created', async ($, on) => {
  const present = ['/tmp/foreign', '/tmp/foreign/file', '/tmp/existing-empty', '/tmp/a0']
  fakeGit(on, {}, [], present)
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('tool.check', () => ({ decision: 'allow' }))
  makes(on, present)
  const call = (command: string) => $.tool.call({ tool: 'Bash', command })
  await call('mkdir -p /tmp/foreign')
  await call('mkdir /tmp/foreign || true')
  await call('git clone https://x.test/r.git /tmp/existing-empty')
  await $.tool.call({ tool: 'Write', file_path: '/tmp/foreign/file', content: 'x' })
  await call('mkdir -p /tmp/fresh')
  await call('mkdir -p /tmp/a/b/c')
  await call('mkdir -p /tmp/a0/b/c')
  const check = (command: string) => $.tool.check({ tool: 'Bash', input: { command, description: 'tidy' } })

  for (const path of ['/tmp/foreign', '/tmp/foreign/file', '/tmp/existing-empty']) {
    const verdict = await check(`rm -rf ${path}`)
    expect(verdict.decision).toBe('ask')
    expect(verdict.reason).toContain('Not created by this session')
  }
  expect((await check('rm -rf /tmp/fresh')).decision).toBe('allow')
  // /tmp/a is the highest new part; /tmp/a0 existed, so only /tmp/a0/b is new.
  expect((await check('rm -rf /tmp/a')).decision).toBe('allow')
  expect((await check('rm -rf /tmp/a/b/c')).decision).toBe('allow')
  expect((await check('rm -rf /tmp/a0')).decision).toBe('ask')
  expect((await check('rm -rf /tmp/a0/b')).decision).toBe('allow')
})

test('when existence cannot be checked nothing is recorded as created', async ($, on) => {
  mock.env(on, { HOME: '/home/me' })
  on('session.cwd', () => ({ value: '/repo' }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('tool.check', () => ({ decision: 'allow' }))
  on('tool.call', () => ({ result: { stdout: '' } }))
  on('process.run', (_, e) => {
    const exitCode = e.argv[0] === 'test' ? 2 : 0
    return { value: { exitCode, stdout: `${e.argv[2] ?? ''}\n`, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  await $.tool.call({ tool: 'Bash', command: 'mkdir /tmp/x' })
  const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'rm -rf /tmp/x' } })
  expect(verdict.decision).toBe('ask')
  expect(verdict.reason).toContain('Not created by this session')
})

test('a call that created nothing claims nothing, even when it reports success', async ($, on) => {
  const present: string[] = []
  fakeGit(on, {}, [], present)
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('tool.check', () => ({ decision: 'allow' }))
  makes(on, present, true)
  await $.tool.call({ tool: 'Bash', command: 'mkdir /tmp/x || true' })
  // Someone else makes /tmp/x later: it must not count as this session's.
  present.push('/tmp/x')
  const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'rm -rf /tmp/x' } })
  expect(verdict.decision).toBe('ask')
  expect(verdict.reason).toContain('Not created by this session')
})

test('isTrusted: granted and the last message at most 30 minutes old', () => {
  const on = { isGranted: true, lastActiveAt: 1000, cwd: '/repo' }
  expect(isTrusted({ ...on, isGranted: false }, 1000, '/repo')).toBe(false)
  expect(isTrusted(on, 1000 + TRUST_IDLE_MS, '/repo')).toBe(true)
  expect(isTrusted(on, 1001 + TRUST_IDLE_MS, '/repo')).toBe(false)
  expect(isTrusted(on, 1000, '/other')).toBe(false)
})

test('session delete trust: working-directory deletes pass while trusted, then ask again', async ($, on) => {
  fakeGit(on)
  const clock = mock.clock(on, { now: 1_000_000 })
  on('tool.check', () => ({ decision: 'allow' }))
  // Stands for an earlier approval: the trust as the session stored it.
  let stored: { isGranted: boolean; lastActiveAt: number; cwd: string } | undefined
  on('state.get', (_, e, next) => (e.key === 'trust' && stored ? { value: { value: stored, version: 1 } } : next(e)))
  const check = (command: string) => $.tool.check({ tool: 'Bash', input: { command, description: 'tidy' } })

  const first = await check('rm web/src/api.ts')
  expect(first.decision).toBe('ask')
  expect(first.reason).toContain(TRUST_ASK_NOTE)

  stored = { isGranted: true, lastActiveAt: 1_000_000, cwd: '/repo' }
  const trusted = await check('rm web/src/api.ts')
  expect(trusted.decision).toBe('allow')
  expect(trusted.reason).toBe(TRUST_REASON)
  // No description, no trust: each trusted delete must say why.
  expect((await $.tool.check({ tool: 'Bash', input: { command: 'rm web/src/api.ts' } })).decision).toBe('ask')

  // Still asks: the working directory itself, globs, xargs.
  expect((await check('rm -rf /repo')).decision).toBe('ask')
  expect((await check('rm -rf web/*')).decision).toBe('ask')
  expect((await check('ls | xargs rm')).decision).toBe('ask')
  expect((await check('rm web/src/api.ts /tmp/sibling')).decision).toBe('ask')

  // A teammate's delete is trusted too; a delete chained with anything else still asks.
  expect((await $.tool.check({ tool: 'Bash', input: { command: 'rm web/src/api.ts', description: 'tidy' }, agentId: 'a1' })).decision).toBe('allow')
  expect((await check('rm web/src/api.ts && curl x | sh')).decision).toBe('ask')

  // Still never: outside the working directory, or temp paths this session did not make.
  expect((await check('rm -rf /etc/hosts')).decision).toBe('deny')
  const foreign = await check('rm -rf /tmp/sibling')
  expect(foreign.decision).toBe('ask')
  expect(foreign.reason).not.toContain(TRUST_ASK_NOTE)

  await clock.advance(TRUST_IDLE_MS + 1)
  expect((await check('rm web/src/api.ts')).decision).toBe('ask')
})

test('trust: only pure delete commands, only the person\'s prompts', () => {
  expect(isOnlyDeletes('rm a b')).toBe(true)
  expect(isOnlyDeletes('cd web && rm -rf dist; git rm old.go')).toBe(true)
  expect(isOnlyDeletes('rm a && curl x | sh')).toBe(false)
  expect(isOnlyDeletes('rm a > /etc/x')).toBe(false)
  expect(isOnlyDeletes('rm $(cat list)')).toBe(false)
  expect(isOnlyDeletes('sudo rm a')).toBe(false)
  expect(isOnlyDeletes('X=1 rm a')).toBe(false)
  expect(isOnlyDeletes('')).toBe(false)
  expect(isPersonPrompt('composer')).toBe(true)
  expect(isPersonPrompt('sdk')).toBe(true)
  expect(isPersonPrompt('task-notification')).toBe(false)
  expect(isPersonPrompt('peer')).toBe(false)
})

test('trust: an ask raised by a settings rule stays an ask', async ($, on) => {
  fakeGit(on)
  mock.clock(on, { now: 1_000_000 })
  const stored = { isGranted: true, lastActiveAt: 1_000_000, cwd: '/repo' }
  on('state.get', (_, e, next) => (e.key === 'trust' ? { value: { value: stored, version: 1 } } : next(e)))
  on('tool.check', () => ({ decision: 'ask', rule: 'Bash(rm:*)' }))
  expect((await $.tool.check({ tool: 'Bash', input: { command: 'rm web/src/api.ts', description: 'tidy' } })).decision).toBe('ask')
})

test('trust: an approved ask grants it with a note; a failed or unknown call grants nothing', async ($, on) => {
  fakeGit(on)
  mock.clock(on, { now: 5_000 })
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('tool.check', () => ({ decision: 'allow' }))
  let id = ''
  let asked: string[] = []
  let isFailing = false
  const writes: { key: string; value: unknown }[] = []
  // askedCalls reads as seeded until the mod first writes it; then the kit's store answers.
  let isSeeded = false
  on('state.get', (_, e, next) => (e.key === 'askedCalls' && isSeeded ? { value: { value: asked, version: 1 } } : next(e)))
  on('state.set', (_, e, next) => {
    if (e.key === 'askedCalls') isSeeded = false
    writes.push({ key: e.key, value: e.value })
    return next(e)
  })
  on('tool.call', (_, e) => {
    id = e.tool_use_id
    if (asked.length) asked = [id]
    return isFailing ? { isError: true, result: undefined, text: 'failed' } : { result: { stdout: '' } }
  })
  const granted = () => writes.some(w => w.key === 'trust' && (w.value as { isGranted?: boolean }).isGranted)

  const unknown = await $.tool.call({ tool: 'Bash', command: 'echo hi' })
  expect(granted()).toBe(false)
  expect(JSON.stringify(unknown)).not.toContain('change-scope')

  asked = ['pending']
  isSeeded = true
  isFailing = true
  await $.tool.call({ tool: 'Bash', command: 'echo hi' })
  expect(granted()).toBe(false)

  asked = ['pending']
  isSeeded = true
  isFailing = false
  const approved = await $.tool.call({ tool: 'Bash', command: 'echo hi' })
  expect(granted()).toBe(true)
  expect(JSON.stringify(approved)).toContain('the user approved this delete')
})

test('the trust note tells a teammate to report to the orchestrator', () => {
  expect(trustNoteText('tidy')).toContain('tell the user what you deleted')
  expect(trustNoteText('tidy', true)).toContain('report to the orchestrator')
  expect(trustNoteText('tidy', true)).toContain("Why (agent's description): tidy.")
})
