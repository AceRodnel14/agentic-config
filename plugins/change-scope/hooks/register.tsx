import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { ChangedFile, ChangeSet, ChangeStatus, DeleteTrust } from '../types'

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

export type Segment = { words: string[]; isNested: boolean }

// Splits a command into the words of each simple command (on ; | & ( ) and newlines).
export function segments(command: string): string[][] {
  return scan(command).map(s => s.words)
}

// Like segments, and says whether a command sits inside ( ... ) or $( ... ).
export function scan(command: string): Segment[] {
  const out: Segment[] = []
  let depth = 0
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
    if (words.length) out.push({ words, isNested: depth > 0 })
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
    else if (';|&()\n'.includes(c)) {
      end()
      if (c === '(') depth++
      else if (c === ')') depth = Math.max(0, depth - 1)
    }
    else {
      word += c
      hasWord = true
    }
  }
  end()
  return out
}

// Joins a path onto the base of a cd: ~ and $ paths stay raw for classify, an unknown base stays unknown.
export function joinBase(base: string, path: string): string {
  if (path.startsWith('/')) return joinPath(path)
  if (path.startsWith('~') || path.includes('$')) return path
  if (base === UNKNOWN) return `${UNKNOWN}/${path}`
  if (base.startsWith('~') || base.includes('$')) return `${base}/${path}`
  return joinPath(base, path)
}

export type Deletion = {
  verb: string
  // Relative to the session's cwd, or absolute.
  // Raw: ~ and $ stay as written; '?/x' marks a path under a directory that could not be followed.
  targets: string[]
  note?: string
  // Targets cannot be listed (xargs input).
  isUnresolved?: boolean
}

const UNKNOWN = '?'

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
  for (const { words: all, isNested } of scan(command)) {
    const seg = all
    let words = seg.filter(w => !/^[A-Za-z_][A-Za-z0-9_]*=/.test(w))
    while (WRAPPERS.has(words[0] ?? '')) {
      words = words.slice(1)
      while (words[0]?.startsWith('-')) words = words.slice(1)
    }
    const [cmd, ...args] = words
    if (!cmd) continue
    const at = (paths: string[]) => paths.map(p => joinBase(base, p))
    if (cmd === 'cd' || cmd === 'pushd' || cmd === 'popd') {
      const dirs = args.filter(a => !a.startsWith('-') || a === '-')
      const dest = dirs[0] ?? '~'
      // A cd that is not plain, or runs in a subshell, leaves every later relative path unknown.
      const isPlain = cmd === 'cd' && !isNested && dest !== '-' && !/[$`]|^~[^/]/.test(dest) && dirs.length <= 1
      base = isPlain ? joinBase(base, dest) : UNKNOWN
    } else if (cmd === 'rm' || cmd === 'rmdir' || cmd === 'unlink' || cmd === 'shred') {
      found.push({ verb: cmd, targets: at(operands(args)) })
    } else if (cmd === 'xargs' && args.some(a => a === 'rm')) {
      found.push({ verb: 'xargs rm', targets: [], note: 'file names come from the piped input', isUnresolved: true })
    } else if (cmd === 'git') {
      let rest = args
      let dir = base
      while (rest[0]?.startsWith('-')) {
        if (rest[0] === '-C' && rest[1]) dir = joinBase(dir, rest[1])
        rest = rest.slice(rest[0] === '-C' || rest[0] === '-c' ? 2 : 1)
      }
      if (rest[0] === 'rm') {
        found.push({ verb: 'git rm', targets: operands(rest.slice(1)).map(p => joinBase(dir, p)) })
      } else if (rest[0] === 'clean' && rest.some(a => /^-[a-z]*f/.test(a) || a === '--force')) {
        found.push({ verb: 'git clean', targets: [joinBase(dir, '.')], note: 'removes untracked files' })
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

// ===== Where a deletion may happen =====

export type Level = 'allow' | 'ask' | 'deny'

export type Verdict = {
  level: Level
  // Targets that are denied for lying outside the working directory.
  outside: string[]
  // Targets that are a temp dir itself or a glob straight in one: never allowed.
  temp: string[]
  // Targets under temp that this session did not create; they ask.
  notCreated: string[]
  // Targets that could not be pinned down (globs, variables, unknown cd, xargs); they ask.
  unresolved: string[]
}

const HAS_GLOB = /[*?[]/
const HAS_VAR = /[$`]/

function trimSlash(dir: string): string {
  return dir.length > 1 ? dir.replace(/\/+$/, '') : dir
}

function isWithin(path: string, dir: string): boolean {
  return dir === '/' ? path !== '/' : path.startsWith(`${dir}/`)
}

// ~ and ~/x become home paths; ~user is returned as is (it cannot be known).
export function expandHome(target: string, home: string): string {
  if (target === '~') return home || target
  return target.startsWith('~/') && home ? `${trimSlash(home)}/${target.slice(2)}` : target
}

// The part of a path before its first glob or variable segment: where every match must lie.
function fixedPrefix(path: string): string {
  const keep: string[] = []
  for (const seg of path.split('/')) {
    if (HAS_GLOB.test(seg) || HAS_VAR.test(seg)) break
    keep.push(seg)
  }
  return keep.join('/')
}

// Rules, strictest wins over all targets:
//   allow  what this session created under a temp dir (`created`: paths it made; under one counts)
//   ask    inside the working directory (the directory itself too), or not pinned down but staying inside it
//          other paths under temp ask (not created by this session)
//   deny   anything else: outside cwd and temp, `/`, home, a temp dir itself or a glob straight in it,
//          a parent of cwd, `~user`, and a target that starts with a variable or substitution
// cwd and tempDirs are absolute (resolve symlinks first); targets are relative to cwd, absolute or raw (~, $).
export function classify(
  cwd: string,
  tempDirs: readonly string[],
  targets: readonly string[],
  home = '',
  created: readonly string[] = [],
): Verdict {
  const root = trimSlash(cwd)
  const temps = tempDirs.map(trimSlash).filter(d => d.startsWith('/') && d !== '/')
  const verdict: Verdict = { level: 'allow', outside: [], temp: [], notCreated: [], unresolved: [] }
  const raise = (level: Level) => {
    if (level === 'deny' || (level === 'ask' && verdict.level === 'allow')) verdict.level = level
  }
  const deny = (target: string) => {
    verdict.outside.push(target)
    raise('deny')
  }
  const unresolved = (target: string) => {
    verdict.unresolved.push(target)
    raise('ask')
  }
  const denyTemp = (target: string) => {
    verdict.temp.push(target)
    raise('deny')
  }
  const notCreated = (target: string) => {
    verdict.notCreated.push(target)
    raise('ask')
  }
  const inTemp = (path: string) => temps.some(d => isWithin(path, d))
  const isCreated = (path: string) => created.some(c => path === c || isWithin(path, c))

  for (const raw of targets) {
    if (raw.startsWith(`${UNKNOWN}/`)) {
      unresolved(raw)
      continue
    }
    const target = expandHome(raw, home)
    if (target.startsWith('~')) {
      // ~user, or ~ with no known home.
      if (target === '~' || target.startsWith('~/')) unresolved(raw)
      else deny(raw)
      continue
    }
    if (HAS_VAR.test(target.charAt(0))) {
      // Starts with a variable or substitution: it can be anywhere.
      deny(raw)
      continue
    }
    const abs = joinPath(root, target)
    const isPattern = HAS_GLOB.test(abs) || HAS_VAR.test(abs)
    const at = isPattern ? joinPath(fixedPrefix(abs) || '/') : abs
    if (at === '/' || (home && at === trimSlash(home))) deny(raw)
    else if (isWithin(root, at)) deny(raw)
    else if (!isPattern && temps.includes(at)) denyTemp(raw)
    else if (isPattern) {
      if (at === root || isWithin(at, root)) unresolved(raw)
      // Never glob a temp dir: it holds other sessions' and programs' files.
      else if (temps.includes(at)) (HAS_GLOB.test(abs) ? denyTemp : unresolved)(raw)
      else if (inTemp(`${at}/x`)) {
        if (!isCreated(at)) notCreated(raw)
        // A variable may climb out of its prefix.
        else if (HAS_VAR.test(abs)) unresolved(raw)
      } else deny(raw)
    } else if (at === root) raise('ask')
    else if (inTemp(at)) {
      if (!isCreated(at)) notCreated(raw)
    } else if (isWithin(at, root)) raise('ask')
    else deny(raw)
  }
  return verdict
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
    if (target.startsWith(`${UNKNOWN}/`) || /[$`~]/.test(target)) continue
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

// ===== Why =====

const MAX_WHY = 120

// One line for a prompt: ANSI escapes and control characters gone, capped with an ellipsis.
export function oneLine(text: string, max: number): string {
  // eslint-disable-next-line no-control-regex
  const clean = text.replace(/\u001b\[[0-9;?]*[ -/]*[@-~]/g, '').replace(/[\u0000-\u001f\u007f-\u009f]+/g, ' ')
  const line = clean.replace(/\s+/g, ' ').trim()
  return line.length > max ? `${line.slice(0, max - 1).trimEnd()}…` : line
}

// The agent's own description of the Bash call, from untrusted input.
export function whyOf(input: unknown): string | undefined {
  const description = (input as { description?: unknown } | null | undefined)?.description
  return typeof description === 'string' ? oneLine(description, MAX_WHY) || undefined : undefined
}

function whyText(why?: string): string {
  const text = why === undefined ? '' : oneLine(why, MAX_WHY)
  return text ? `Why (agent's description): ${text}.` : 'Why: not given.'
}

export function outsideReason(paths: readonly string[]): string {
  const shown = paths.slice(0, 5).join(', ') + (paths.length > 5 ? ` (+${paths.length - 5} more)` : '')
  return `change-scope: deleting outside the working directory is never allowed: ${shown}`
}

export function tempReason(paths: readonly string[]): string {
  return `change-scope: only delete what this session created; never glob a temp dir: ${paths.slice(0, 5).join(', ')}`
}

// The ask when the files could not be listed.
export function unlistedReason(why?: string): string {
  return `${whyText(why)} Blast radius: this command deletes files (could not list them). OK to delete?`
}

export function describeImpact(
  deletions: readonly Deletion[],
  impact: Impact,
  why?: string,
  notCreated: readonly string[] = [],
): string {
  const verbs = [...new Set(deletions.map(d => d.verb))].join(', ')
  const notes = [...new Set(deletions.flatMap(d => (d.note ? [d.note] : [])))]
  const parts = [whyText(why)]
  if (notCreated.length) parts.push(`Not created by this session: ${notCreated.slice(0, 5).join(', ')}.`)
  parts.push(`Blast radius (${verbs}):`)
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

// ===== Session delete trust =====
// Once the person approves a delete inside the working directory, later ones in this session
// pass without a prompt while their last message (or approval) is under 30 minutes old.

export const TRUST_IDLE_MS = 30 * 60_000
const MAX_IDS = 50
const trust = atom({ plugin: 'change-scope', key: 'trust' } as const, { isGranted: false, lastActiveAt: 0, cwd: '' })
// Delete calls that asked (pending approval) and that passed under trust, by tool_use_id.
const askedCalls = atom({ plugin: 'change-scope', key: 'askedCalls' } as const, [])
const trustedCalls = atom({ plugin: 'change-scope', key: 'trustedCalls' } as const, [])

// Prompts that count as the person talking: typed, from a phone/web client, or the host app's
// own turn (`sdk`: the desktop app sends the person's messages this way; a scripted `claude -p`
// counts too). Notifications, peers, teammates and schedules do not.
const PERSON_ORIGINS = new Set(['composer', 'bridge', 'sdk'])

export function isPersonPrompt(kind: string): boolean {
  return PERSON_ORIGINS.has(kind)
}

// Trust only lifts the prompt off a command that does nothing but delete: every part is a plain
// rm/rmdir/unlink, git rm or cd, with no redirection, substitution, wrapper or env assignment.
const TRUSTED_VERBS = new Set(['rm', 'rmdir', 'unlink', 'cd'])

export function isOnlyDeletes(command: string): boolean {
  if (/[`<>]|\$\(/.test(command)) return false
  const segments = scan(command)
  return (
    segments.length > 0 &&
    segments.every(({ words: [cmd, sub] }) => TRUSTED_VERBS.has(cmd ?? '') || (cmd === 'git' && sub === 'rm'))
  )
}

// Granted for this working directory, and the last message at most 30 minutes ago.
export function isTrusted(state: DeleteTrust, now: number, cwd: string): boolean {
  return state.isGranted && state.cwd === cwd && now - state.lastActiveAt <= TRUST_IDLE_MS
}

// Only fully resolved targets strictly inside the working directory: never the directory
// itself, globs, variables, an unknown cd, xargs, or temp paths of others.
export function isTrustable(where: Verdict, targets: readonly string[], cwd: string): boolean {
  return where.level === 'ask' && !where.notCreated.length && !where.unresolved.length && !targets.includes(cwd)
}

export const TRUST_ASK_NOTE =
  'Approving lets this session delete inside the working directory without asking, until 30 minutes pass with no message from you.'
export const TRUST_REASON = 'change-scope: allowed under session delete trust (inside the working directory, last message under 30 minutes ago)'
// A teammate or subagent reports to the orchestrator, which relays it to the person.
export function trustNoteText(why?: string, isAgent = false): string {
  const tell = isAgent
    ? 'In your report to the orchestrator, list what you deleted and why, and that it was allowed under that trust.'
    : 'In your reply, tell the user what you deleted and that it was allowed under that trust.'
  return `change-scope: this delete ran without a prompt under the 30-minute session delete trust (${whyText(why)}). ${tell}`
}
export const GRANTED_NOTE =
  'change-scope: the user approved this delete; later deletes inside the working directory run without a prompt until 30 minutes pass with no message from them. Each time one does, say so in your reply.'

function remembered(list: readonly string[], id: string): string[] {
  return [...list.filter(x => x !== id), id].slice(-MAX_IDS)
}

// After a Bash call ran: an approved ask grants the trust; a call that passed under it, or the
// grant itself, gets a note telling the model to say so. A rejected or failed call grants nothing.
async function trustNote<R extends { isError?: true; context?: readonly string[] }>(
  $: EngineInterface,
  id: string | undefined,
  input: unknown,
  result: R,
): Promise<R> {
  if (!id) return result
  const add = (note: string): R => ({ ...result, context: [...(result.context ?? []), note] })
  if ((await read($, trustedCalls)).includes(id)) {
    await update($, trustedCalls, list => list.filter(x => x !== id))
    const isAgent = !!(input as { agentId?: unknown } | null)?.agentId
    return add(trustNoteText(whyOf(input), isAgent))
  }
  if (!(await read($, askedCalls)).includes(id)) return result
  await update($, askedCalls, list => list.filter(x => x !== id))
  if (result.isError) return result
  await grantTrust($)
  return add(GRANTED_NOTE)
}

async function grantTrust($: EngineInterface) {
  const now = await $.clock.now()
  const cwd = (await realPath($, await $.session.cwd())) ?? (await $.session.cwd())
  await update($, trust, () => ({ isGranted: true, lastActiveAt: now, cwd }))
}

// Whether this delete passes under trust; an expired trust is dropped so the next approval re-grants.
async function checkTrust($: EngineInterface, cwd: string): Promise<boolean> {
  const state = await read($, trust)
  if (!state.isGranted) return false
  if (isTrusted(state, await $.clock.now(), cwd)) return true
  await update($, trust, t => ({ ...t, isGranted: false }))
  return false
}

// ===== Symlinks =====

// The real path of an absolute path: realpath of its deepest existing part, the rest appended.
export async function realPath($: EngineInterface, path: string): Promise<string | undefined> {
  const tail: string[] = []
  let head = path
  for (let i = 0; i < 40; i++) {
    const run = await $.process.run(['realpath', '--', head], { timeoutMs: 5_000 })
    const real = run.stdout.trim()
    if (run.exitCode === 0 && real.startsWith('/')) return joinPath(real, ...tail)
    if (head === '/' || head === '') return undefined
    tail.unshift(head.slice(head.lastIndexOf('/') + 1))
    head = head.slice(0, head.lastIndexOf('/')) || '/'
  }
  return undefined
}

// Plain literal paths are replaced by their real path; anything else, or a failure, is kept
// (failure becomes unknown, which asks).
async function resolveTargets($: EngineInterface, cwd: string, home: string, targets: readonly string[]) {
  const out: string[] = []
  for (const raw of targets) {
    const target = expandHome(raw, home)
    if (raw.startsWith(`${UNKNOWN}/`) || HAS_GLOB.test(target) || HAS_VAR.test(target) || target.startsWith('~')) {
      out.push(raw)
      continue
    }
    const real = await realPath($, joinPath(cwd, target))
    out.push(real ?? `${UNKNOWN}/${raw}`)
  }
  return out
}

// ===== Temp paths this session created =====

const MAX_CREATED = 200
const created = atom({ plugin: 'change-scope', key: 'created' } as const, [])

const OPTIONS_WITH_VALUE = new Set(['-m', '--mode'])

function operandsOf(args: readonly string[]): string[] {
  const out: string[] = []
  for (let i = 0; i < args.length; i++) {
    const a = args[i] ?? ''
    if (a === '--') return [...out, ...args.slice(i + 1)]
    if (a.startsWith('-')) i += OPTIONS_WITH_VALUE.has(a) && !a.includes('=') ? 1 : 0
    else out.push(a)
  }
  return out
}

// Absolute paths a command created, from what it names (mkdir, git clone) or prints (mktemp alone).
export function createdBy(tool: string, input: unknown, stdout: string, tempDirs: readonly string[]): string[] {
  const args = (input && typeof input === 'object' ? input : {}) as Record<string, unknown>
  const temps = tempDirs.map(trimSlash)
  const paths: string[] = []
  if (tool === 'Write' && typeof args.file_path === 'string') paths.push(args.file_path)
  if (tool === 'Bash' && typeof args.command === 'string') {
    const segs = segments(args.command)
    for (const [cmd, ...rest] of segs) {
      const ops = operandsOf(rest)
      if (cmd === 'mkdir') paths.push(...ops)
      else if (cmd === 'git' && rest[0] === 'clone') paths.push(...operandsOf(rest.slice(1)).slice(1, 2))
    }
    // Only a lone mktemp: other commands' output could name files this session did not make.
    const lone = segs.length === 1 && segs[0]?.[0] === 'mktemp' ? segs[0] : undefined
    // -u / --dry-run print a name and create nothing.
    if (lone && !lone.some(a => a === '-u' || a === '--dry-run')) paths.push(...stdout.split('\n').map(l => l.trim()))
  }
  return paths
    .filter(p => p.startsWith('/') && !/[$`*?[]/.test(p))
    .map(p => joinPath(p))
    .filter(p => temps.some(d => isWithin(p, d)))
}

async function tempDirs($: EngineInterface): Promise<string[]> {
  const dirs = ['/tmp', await $.env.get('TMPDIR')].flatMap(d => (d?.startsWith('/') ? [d] : []))
  return Promise.all(dirs.map(async d => (await realPath($, d)) ?? d))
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

// Whether a path exists (a dangling symlink counts); undefined when that cannot be told.
async function exists($: EngineInterface, path: string): Promise<boolean | undefined> {
  const probe = async (flag: string) => (await $.process.run(['test', flag, '--', path], { timeoutMs: 5_000 })).exitCode
  const code = await probe('-e')
  if (code === 0) return true
  if (code !== 1) return undefined
  const link = await probe('-L')
  return link === 0 ? true : link === 1 ? false : undefined
}

// The highest part of a path that does not exist yet (what mkdir -p / Write will create).
// Nothing when the leaf exists already or when existence cannot be checked: fail closed.
export async function firstMissing($: EngineInterface, path: string, temps: readonly string[]): Promise<string | undefined> {
  const dir = temps.map(trimSlash).find(d => isWithin(path, d))
  if (!dir) return undefined
  let at = dir
  for (const part of path.slice(dir.length + 1).split('/')) {
    at = `${at}/${part}`
    const found = await exists($, at)
    if (found === undefined) return undefined
    if (!found) return at
  }
  return undefined
}

// Before the call: which of the paths it names are new. Errors mean none.
async function newPaths($: EngineInterface, tool: string, input: unknown): Promise<string[]> {
  if (tool !== 'Write' && tool !== 'Bash') return []
  try {
    const temps = await tempDirs($)
    const found = await Promise.all(createdBy(tool, input, '', temps).map(p => firstMissing($, p, temps)))
    return found.filter((p): p is string => p !== undefined)
  } catch {
    return []
  }
}

// After a successful call: the new paths it made, and what a lone mktemp printed.
async function remember($: EngineInterface, tool: string, input: unknown, result: unknown, fresh: readonly string[]) {
  if (tool !== 'Write' && tool !== 'Bash') return
  const out = (result as { stdout?: unknown } | null)?.stdout
  const temps = await tempDirs($)
  const named = createdBy(tool, input, '', temps)
  const printed = createdBy(tool, input, typeof out === 'string' ? out : '', temps).filter(p => !named.includes(p))
  // Only what exists now: a failed `mkdir x || true` must not claim x for later.
  const made = (await Promise.all([...fresh, ...printed].map(async p => ((await exists($, p)) ? p : '')))).filter(Boolean)
  if (!made.length) return
  const real = await Promise.all(made.map(async p => (await realPath($, p)) ?? p))
  await update($, created, list => [...new Set([...list, ...real])].slice(-MAX_CREATED))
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
    const fresh = await newPaths($, e.tool, e)
    let result = await next(e)
    if (!FILE_TOOLS.has(e.tool) || result.deny !== undefined) return result
    if (e.tool === 'Bash') result = await trustNote($, e.tool_use_id, e, result).catch(() => result)
    if (!result.isError) await remember($, e.tool, e, result.result, fresh).catch(() => undefined)
    const before = await read($, changes)
    const after = await refresh($).catch(() => before)
    if (!sameFiles(before, after) && after?.files.length && !(await read($, hasOpened))) {
      await update($, hasOpened, () => true)
      void $.ui.open({ id: PANE, title: TITLE })
    }
    return result
  })

  // Bash deletions: under temp they pass, outside the working directory they are denied,
  // inside it they go to the person with the blast radius. A deny beneath stays; an error asks.
  on('tool.check', { tool: 'Bash' }, async ($, e, next) => {
    const verdict = await next(e)
    const command = (e.input as { command?: unknown } | null)?.command
    if (verdict.decision === 'deny' || typeof command !== 'string') return verdict
    const deletions = findDeletions(command)
    if (!deletions.length) return verdict
    const cwd = (await realPath($, await $.session.cwd())) ?? (await $.session.cwd())
    const home = (await $.env.get('HOME')) ?? ''
    const temps = await tempDirs($)
    const raw = deletions.flatMap(d => (d.isUnresolved ? [...d.targets, `${UNKNOWN}/`] : d.targets))
    const targets = await resolveTargets($, cwd, home, raw)
    const where = classify(cwd, temps, targets, home, await read($, created))
    if (where.level === 'allow') return verdict
    if (where.level === 'deny') {
      const reasons = [where.outside.length ? outsideReason(where.outside) : '', where.temp.length ? tempReason(where.temp) : '']
      return { decision: 'deny', reason: reasons.filter(Boolean).join('; ') }
    }
    // Only asks for the working directory are trusted; temp paths of others still ask.
    // Trust covers the main loop and teammates alike, a command that only deletes and says why
    // (its description, so each delete can be traced), and never
    // an ask a settings rule, another hook or plugin, or a setting raised.
    const isRaisedElsewhere = verdict.decision === 'ask' && !!(verdict.rule || verdict.hook || verdict.setting || verdict.plugin)
    const trustable =
      !isRaisedElsewhere && !!whyOf(e.input) && isOnlyDeletes(command) && isTrustable(where, targets, cwd)
    if (trustable && (await checkTrust($, cwd))) {
      if (e.tool_use_id) await update($, trustedCalls, list => remembered(list, e.tool_use_id as string))
      return { decision: 'allow', reason: TRUST_REASON }
    }
    if (trustable && e.tool_use_id) await update($, askedCalls, list => remembered(list, e.tool_use_id as string))
    const impact = await assess($, cwd, deletions)
    const reason = describeImpact(deletions, impact, whyOf(e.input), where.notCreated)
    return { decision: 'ask', reason: trustable ? `${reason} ${TRUST_ASK_NOTE}` : reason }
  }).catch((_$, e) => ({ decision: 'ask', reason: unlistedReason(whyOf(e.input)) }))

  // The person's own messages keep the delete trust alive; a failure never blocks the prompt.
  on('prompt.submit', async ($, e, next) => {
    if (isPersonPrompt(e.origin.kind)) {
      const now = await $.clock.now()
      await update($, trust, t => ({ ...t, lastActiveAt: now }))
    }
    return next(e)
  }).catch(($, e, next) => next(e))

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
