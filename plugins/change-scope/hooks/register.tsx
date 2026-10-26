import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { ChangedFile, ChangeSet, ChangeStatus } from '../types'

const PANE = 'change-scope'
const TITLE = 'Changes'
const MAX_LISTED = 12

const changes = atom({ plugin: 'change-scope', key: 'changes' } as const, null)
// The pane opens by itself once per session, on the first change a tool makes.
const hasOpened = atom({ plugin: 'change-scope', key: 'hasOpened' } as const, false)

const COLOR: Record<ChangeStatus, string> = { A: 'success', M: 'warning', D: 'error', '?': 'claude' }
const FILE_TOOLS = new Set(['Edit', 'Write', 'NotebookEdit', 'Bash'])

// ===== Paths =====

export function folderOf(path: string): string {
  const i = path.lastIndexOf('/')
  return i < 0 ? '' : path.slice(0, i + 1)
}

export function baseName(path: string): string {
  return path.slice(path.lastIndexOf('/') + 1)
}

// Joins and normalises POSIX paths ('.' and '..'); an absolute part restarts the path.
export function joinPath(...parts: string[]): string {
  const out: string[] = []
  let isAbsolute = false
  for (const part of parts) {
    if (part.startsWith('/')) {
      out.length = 0
      isAbsolute = true
    }
    for (const seg of part.split('/')) {
      if (seg === '' || seg === '.') continue
      if (seg === '..' && out.length && out[out.length - 1] !== '..') out.pop()
      else if (seg !== '..' || !isAbsolute) out.push(seg)
    }
  }
  return (isAbsolute ? '/' : '') + out.join('/')
}

// "templates/app/: Dockerfile, .env.example; ./: README.md" (+N more past the limit).
export function byFolder(paths: readonly string[], limit = MAX_LISTED): string {
  const groups = new Map<string, string[]>()
  for (const p of paths.slice(0, limit)) {
    const dir = folderOf(p) || './'
    groups.set(dir, [...(groups.get(dir) ?? []), baseName(p)])
  }
  const text = [...groups].map(([dir, names]) => `${dir}: ${names.join(', ')}`).join('; ')
  return paths.length > limit ? `${text} (+${paths.length - limit} more)` : text
}

export function groupFiles(files: readonly ChangedFile[]): [string, ChangedFile[]][] {
  const groups = new Map<string, ChangedFile[]>()
  for (const f of [...files].sort((a, b) => a.path.localeCompare(b.path))) {
    const dir = folderOf(f.path)
    groups.set(dir, [...(groups.get(dir) ?? []), f])
  }
  return [...groups].sort(([a], [b]) => (a === '' ? -1 : b === '' ? 1 : a.localeCompare(b)))
}

// ===== Shell parsing (enough for a guard, not a shell) =====

// Splits a command into the words of each simple command (on ; | & ( ) and newlines).
export function segments(command: string): string[][] {
  const out: string[][] = []
  let words: string[] = []
  let word = ''
  let hasWord = false
  let quote = ''
  const flush = () => {
    if (hasWord) words.push(word)
    word = ''
    hasWord = false
  }
  const end = () => {
    flush()
    if (words.length) out.push(words)
    words = []
  }
  for (let i = 0; i < command.length; i++) {
    const c = command.charAt(i)
    if (quote) {
      if (c === quote) quote = ''
      else if (c === '\\' && quote === '"' && i + 1 < command.length) word += command.charAt(++i)
      else word += c
    } else if (c === "'" || c === '"') {
      quote = c
      hasWord = true
    } else if (c === '\\' && i + 1 < command.length) {
      word += command.charAt(++i)
      hasWord = true
    } else if (c === ' ' || c === '\t') flush()
    else if (';|&()\n'.includes(c)) end()
    else {
      word += c
      hasWord = true
    }
  }
  end()
  return out
}

export type Deletion = {
  verb: string
  // Relative to the session's cwd, or absolute.
  targets: string[]
  note?: string
}

const WRAPPERS = new Set(['sudo', 'command', 'exec', 'nohup', 'time', 'nice', 'env'])

function operands(words: readonly string[]): string[] {
  const dash = words.indexOf('--')
  const before = dash < 0 ? words : words.slice(0, dash)
  const after = dash < 0 ? [] : words.slice(dash + 1)
  return [...before.filter(w => !w.startsWith('-')), ...after]
}

// The deletions a Bash command would make: rm, rmdir, unlink, git rm, git clean,
// find -delete / -exec rm, xargs rm. `cd` earlier in the command moves the base.
export function findDeletions(command: string): Deletion[] {
  const found: Deletion[] = []
  let base = ''
  for (const seg of segments(command)) {
    let words = seg.filter(w => !/^[A-Za-z_][A-Za-z0-9_]*=/.test(w))
    while (WRAPPERS.has(words[0] ?? '')) {
      words = words.slice(1)
      while (words[0]?.startsWith('-')) words = words.slice(1)
    }
    const [cmd, ...args] = words
    if (!cmd) continue
    const at = (paths: string[]) => paths.map(p => joinPath(base, p))
    if (cmd === 'cd') {
      base = joinPath(base, args[0] ?? '/')
    } else if (cmd === 'rm' || cmd === 'rmdir' || cmd === 'unlink' || cmd === 'shred') {
      found.push({ verb: cmd, targets: at(operands(args)) })
    } else if (cmd === 'xargs' && args.some(a => a === 'rm')) {
      found.push({ verb: 'xargs rm', targets: [], note: 'file names come from the piped input' })
    } else if (cmd === 'git') {
      let rest = args
      let dir = base
      while (rest[0]?.startsWith('-')) {
        if (rest[0] === '-C' && rest[1]) dir = joinPath(dir, rest[1])
        rest = rest.slice(rest[0] === '-C' || rest[0] === '-c' ? 2 : 1)
      }
      if (rest[0] === 'rm') {
        found.push({ verb: 'git rm', targets: operands(rest.slice(1)).map(p => joinPath(dir, p)) })
      } else if (rest[0] === 'clean' && rest.some(a => /^-[a-z]*f/.test(a) || a === '--force')) {
        found.push({ verb: 'git clean', targets: [joinPath(dir, '.')], note: 'removes untracked files' })
      }
    } else if (cmd === 'find') {
      const exec = args.findIndex(a => a === '-exec' || a === '-execdir')
      if (args.includes('-delete') || (exec >= 0 && ['rm', 'unlink', 'rmdir'].includes(args[exec + 1] ?? ''))) {
        const expr = args.findIndex(a => a.startsWith('-'))
        const roots = expr < 0 ? args : args.slice(0, expr)
        found.push({ verb: 'find', targets: at(roots.length ? roots : ['.']), note: 'every match under it' })
      }
    }
  }
  return found
}

// ===== References =====

const JS_LIKE = /\.(ts|tsx|js|jsx|mjs|cjs|vue|svelte)$/

// Strings whose presence in another file suggests it depends on the deleted path.
export function referenceTerms(path: string, isDir: boolean): string[] {
  const name = baseName(path)
  if (isDir) return path.includes('/') ? [path] : [`${path}/`]
  const stem = name.includes('.') ? name.slice(0, name.lastIndexOf('.')) : name
  const terms = new Set<string>()
  if (name.length >= 3) terms.add(name)
  if (path.includes('/') && stem) terms.add(path.slice(0, path.length - name.length) + stem)
  if (JS_LIKE.test(name) && stem) {
    terms.add(`/${stem}'`)
    terms.add(`/${stem}"`)
  }
  if (name.endsWith('.py') && stem.length >= 3) {
    terms.add(`import ${stem}`)
    terms.add(`.${stem} import`)
    terms.add(`from ${stem} import`)
  }
  return [...terms]
}

export type Impact = {
  deleted: string[]
  outside: string[]
  mentions: string[]
  samePackage: string[]
}

async function git($: EngineInterface, cwd: string, args: readonly string[]): Promise<string | undefined> {
  const run = await $.process.run(['git', '-C', cwd, ...args], { timeoutMs: 10_000 })
  return run.exitCode === 0 ? run.stdout : undefined
}

function lines(text: string | undefined): string[] {
  return (text ?? '').split('\n').filter(Boolean)
}

export async function assess($: EngineInterface, cwd: string, deletions: readonly Deletion[]): Promise<Impact> {
  const impact: Impact = { deleted: [], outside: [], mentions: [], samePackage: [] }
  const root = (await git($, cwd, ['rev-parse', '--show-toplevel']))?.trim()
  const terms = new Set<string>()
  for (const target of deletions.flatMap(d => d.targets)) {
    const abs = joinPath(cwd, target)
    if (!root || (abs !== root && !abs.startsWith(`${root}/`))) {
      impact.outside.push(abs)
      continue
    }
    const rel = abs.slice(root.length + 1)
    const files = lines(await git($, root, ['ls-files', '-co', '--exclude-standard', '--', rel || '.']))
    const isDir = files.length > 1 || (files.length === 1 && files[0] !== rel)
    impact.deleted.push(...(files.length ? files : [rel || '.']))
    if (rel && !/[*?[]/.test(rel)) for (const t of referenceTerms(rel, isDir)) terms.add(t)
  }
  const gone = new Set(impact.deleted)
  if (root && terms.size) {
    const args = [...terms].flatMap(t => ['-e', t])
    const hits = lines(await git($, root, ['grep', '-l', '-I', '-F', ...args]))
    impact.mentions = hits.filter(f => !gone.has(f))
  }
  // A deleted Go file's package-mates compile with it.
  const goDirs = new Set(impact.deleted.filter(f => f.endsWith('.go')).map(folderOf))
  if (root) {
    for (const dir of goDirs) {
      const mates = lines(await git($, root, ['ls-files', '--', `${dir || '.'}`]))
      impact.samePackage.push(...mates.filter(f => folderOf(f) === dir && f.endsWith('.go') && !gone.has(f)))
    }
  }
  return impact
}

export function describeImpact(deletions: readonly Deletion[], impact: Impact): string {
  const verbs = [...new Set(deletions.map(d => d.verb))].join(', ')
  const notes = [...new Set(deletions.flatMap(d => (d.note ? [d.note] : [])))]
  const parts = [`Blast radius (${verbs}):`]
  if (impact.deleted.length) parts.push(`deletes ${impact.deleted.length} file(s): ${byFolder(impact.deleted)}.`)
  if (impact.outside.length) parts.push(`Outside the repo: ${impact.outside.slice(0, 5).join(', ')}.`)
  if (notes.length) parts.push(`Note: ${notes.join('; ')}.`)
  parts.push(
    impact.mentions.length
      ? `May be affected (they mention it): ${byFolder(impact.mentions)}.`
      : 'No other file mentions it.',
  )
  if (impact.samePackage.length) parts.push(`Same Go package: ${byFolder(impact.samePackage)}.`)
  parts.push('OK to delete?')
  return parts.join(' ')
}

// ===== Changed files =====

export async function collect($: EngineInterface, cwd: string): Promise<ChangeSet | null> {
  const root = (await git($, cwd, ['rev-parse', '--show-toplevel']))?.trim()
  if (!root) return null
  const branch = (await git($, root, ['rev-parse', '--abbrev-ref', 'HEAD']))?.trim() ?? 'HEAD'
  const upstream = (await git($, root, ['rev-parse', '--abbrev-ref', 'origin/HEAD']))?.trim()
  const mergeBase = upstream ? (await git($, root, ['merge-base', 'HEAD', upstream]))?.trim() : undefined
  const hasHead = (await git($, root, ['rev-parse', '--verify', '-q', 'HEAD'])) !== undefined
  const from = mergeBase ?? (hasHead ? 'HEAD' : undefined)

  const files = new Map<string, ChangedFile>()
  const uncommitted = new Set(hasHead ? lines(await git($, root, ['diff', '--name-only', '--no-renames', 'HEAD'])) : [])
  if (from) {
    for (const line of lines(await git($, root, ['diff', '--name-status', '--no-renames', from]))) {
      const [code, path] = line.split('\t')
      if (!path) continue
      const status: ChangeStatus = code === 'A' ? 'A' : code === 'D' ? 'D' : 'M'
      files.set(path, { path, status, isUncommitted: uncommitted.has(path) })
    }
    for (const line of lines(await git($, root, ['diff', '--numstat', '--no-renames', from]))) {
      const [added, removed, path] = line.split('\t')
      const f = path ? files.get(path) : undefined
      if (f && added !== '-') files.set(f.path, { ...f, added: Number(added), removed: Number(removed) })
    }
  }
  for (const path of lines(await git($, root, ['ls-files', '--others', '--exclude-standard']))) {
    files.set(path, { path, status: '?', isUncommitted: true })
  }
  const base = mergeBase && upstream ? upstream : 'uncommitted'
  return { branch, base, files: [...files.values()] }
}

export function summary(set: ChangeSet | null): string {
  if (!set) return 'Not a git repository.'
  if (!set.files.length) return `${set.branch}: no changes vs ${set.base}.`
  const groups = groupFiles(set.files)
  const head = `${set.branch} vs ${set.base}: ${set.files.length} file(s) in ${groups.length} folder(s) (● uncommitted)`
  const body = groups.map(([dir, list]) =>
    [`${dir || './'}`, ...list.map(f => `  ${f.status} ${baseName(f.path)}${stat(f)}${f.isUncommitted ? ' ●' : ''}`)].join('\n'),
  )
  return [head, ...body].join('\n')
}

function stat(f: ChangedFile): string {
  if (f.added === undefined) return ''
  return ` +${f.added} −${f.removed ?? 0}`
}

let refreshing: Promise<ChangeSet | null> | undefined

// One refresh at a time; a call during one waits for it and then runs again.
async function refresh($: EngineInterface): Promise<ChangeSet | null> {
  const prior = refreshing
  const run = (async () => {
    await prior?.catch(() => undefined)
    const set = await collect($, await $.session.cwd())
    await update($, changes, () => set)
    return set
  })()
  refreshing = run
  return run
}

function sameFiles(a: ChangeSet | null, b: ChangeSet | null): boolean {
  const key = (s: ChangeSet | null) => JSON.stringify(s?.files ?? [])
  return key(a) === key(b)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'changes', description: 'Show the files changed on this branch, grouped by folder' })
    const started = await next(e)
    void refresh($).catch(() => undefined)
    return started
  })

  on('command.run', { command: 'changes' }, async $ => {
    const set = await refresh($)
    await update($, hasOpened, () => true)
    await $.ui.open({ id: PANE, title: TITLE })
    return { text: summary(set) }
  })

  on('tool.call', async ($, e, next) => {
    const result = await next(e)
    if (!FILE_TOOLS.has(e.tool) || result.deny !== undefined) return result
    const before = await read($, changes)
    const after = await refresh($).catch(() => before)
    if (!sameFiles(before, after) && after?.files.length && !(await read($, hasOpened))) {
      await update($, hasOpened, () => true)
      void $.ui.open({ id: PANE, title: TITLE })
    }
    return result
  })

  // Every Bash deletion goes to the person with its blast radius; a deny beneath stays.
  on('tool.check', { tool: 'Bash' }, async ($, e, next) => {
    const verdict = await next(e)
    const command = (e.input as { command?: unknown }).command
    if (verdict.decision === 'deny' || typeof command !== 'string') return verdict
    const deletions = findDeletions(command)
    if (!deletions.length) return verdict
    const impact = await assess($, await $.session.cwd(), deletions)
    return { decision: 'ask', reason: describeImpact(deletions, impact) }
  }).catch(() => ({ decision: 'ask', reason: 'Blast radius: this command deletes files (could not list them). OK to delete?' }))

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const set = await read($, changes)
    if (!set) return <Text dimColor>Not a git repository (or not read yet).</Text>
    if (!set.files.length) return <Text dimColor>{set.branch}: no changes vs {set.base}.</Text>
    const groups = groupFiles(set.files)
    return (
      <Box flexDirection="column">
        <Text dimColor wrap="truncate-end">
          {set.branch} vs {set.base} · {set.files.length} files in {groups.length} folders · ● uncommitted
        </Text>
        {groups.map(([dir, list]) => {
          const added = list.reduce((n, f) => n + (f.added ?? 0), 0)
          const removed = list.reduce((n, f) => n + (f.removed ?? 0), 0)
          return (
            <Box key={dir || '.'} flexDirection="column">
              <Box justifyContent="space-between">
                <Text bold wrap="truncate-start">
                  {dir || './'}
                </Text>
                <Text dimColor tabular>
                  {' '}
                  {list.length} · +{added} −{removed}
                </Text>
              </Box>
              {list.map(f => (
                <Box key={f.path} justifyContent="space-between">
                  <Text wrap="truncate-end">
                    {'  '}
                    <Text color={COLOR[f.status]}>{f.status}</Text> {baseName(f.path)}
                    {f.isUncommitted ? ' ●' : ''}
                  </Text>
                  <Text dimColor tabular>
                    {stat(f)}
                  </Text>
                </Box>
              ))}
            </Box>
          )
        })}
      </Box>
    )
  })
}
