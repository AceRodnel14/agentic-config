import type { On } from 'claude-code'
import { expect, test } from 'claude-code/testing'

import { byFolder, describeImpact, findDeletions, joinPath, referenceTerms, summary } from '../hooks/register'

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

function fakeGit(on: On) {
  on('session.cwd', () => ({ value: '/repo' }))
  on('process.run', (_, e) => {
    const key = e.argv.slice(3).join(' ')
    const stdout = GIT[key]
    const exitCode = stdout === undefined ? 1 : 0
    return { value: { exitCode, stdout: stdout ?? '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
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
  expect(verdict.reason).toContain('deletes 1 file(s): web/src/: api.ts')
  expect(verdict.reason).toContain('May be affected (they mention it): web/src/: App.tsx')
  expect(verdict.reason).toContain('OK to delete?')
})

test('a deny beneath stays a deny', async ($, on) => {
  fakeGit(on)
  on('tool.check', () => ({ decision: 'deny', reason: 'rule' }))
  const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'rm web/src/api.ts' } })
  expect(verdict.decision).toBe('deny')
})

test('describeImpact without references says so', () => {
  const text = describeImpact([{ verb: 'rm', targets: ['x'] }], { deleted: ['x'], outside: [], mentions: [], samePackage: [] })
  expect(text).toBe('Blast radius (rm): deletes 1 file(s): ./: x. No other file mentions it. OK to delete?')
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
