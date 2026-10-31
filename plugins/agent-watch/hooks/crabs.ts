// Pixel crabs for the Agents pane: one costume and colour per teammate, drawn as SVG cells on
// the desktop and as a small coloured text crab in the terminal. Our own sprites: nothing copied.

import type { AgentRunStatus } from '../types'

export type Costume =
  | 'captain'
  | 'detective'
  | 'astronaut'
  | 'explorer'
  | 'engineer'
  | 'painter'
  | 'builder'
  | 'inspector'
  | 'plain'

type Look = { costume: Costume; colour: string }

// Fixed per role (platform-std teammates); the orchestrator is the main session's captain.
const ROLES: Record<string, Look> = {
  orchestrator: { costume: 'captain', colour: '#22b8cf' },
  reviewer: { costume: 'detective', colour: '#e03131' },
  rnd: { costume: 'astronaut', colour: '#12b886' },
  rea: { costume: 'explorer', colour: '#9c36b5' },
  backend: { costume: 'engineer', colour: '#1c7ed6' },
  frontend: { costume: 'painter', colour: '#37b24d' },
  infra: { costume: 'builder', colour: '#f59f00' },
  qa: { costume: 'inspector', colour: '#fcc419' },
}

// Other subagents: a plain crab in a spare colour by start order, never grey and never a role's.
export const SPARES = ['#e64980', '#4c6ef5', '#82c91e', '#7950f2', '#0c8599', '#c2255c'] as const

export function isRole(name: string): boolean {
  return name in ROLES
}

export function lookOf(name: string, spare = 0): Look {
  return ROLES[name] ?? { costume: 'plain', colour: SPARES[((spare % SPARES.length) + SPARES.length) % SPARES.length] ?? SPARES[0] }
}

// ===== Sprite =====

const W = 16
const H = 10
// CSS px per sprite cell: taller than wide, so the crab spans the row's five lines.
const SCALE_X = 6
const SCALE_Y = 8

// Two working frames: claws up, claws out. B body, K eye.
const FRAMES = [
  [
    '................',
    '................',
    '................',
    '.BB..........BB.',
    '.B.B........B.B.',
    '...BBBBBBBBBB...',
    '..BBBKBBBBKBBB..',
    '..BBBBBBBBBBBB..',
    '...BBBBBBBBBB...',
    '...B.B.BB.B.B...',
  ],
  [
    '................',
    '................',
    '................',
    '................',
    'BB............BB',
    'B..BBBBBBBBBB..B',
    '..BBBKBBBBKBBB..',
    '..BBBBBBBBBBBB..',
    '...BBBBBBBBBB...',
    '..B..B.BB.B..B..',
  ],
] as const

type Overlay = { rows: Record<number, string>; colours: Record<string, string> }

// Costume pixels drawn over the body; '.' leaves the cell as it is.
const COSTUMES: Record<Costume, Overlay> = {
  captain: {
    rows: { 2: '......HHHH......', 3: '.....hhhhhh.....', 4: '....KKKKKKKK....' },
    colours: { H: '#f8f9fa', h: '#1d3557' },
  },
  detective: {
    rows: {
      2: '......HhHh......',
      3: '.....hHhHhH.....',
      4: '....HHHHHHHH....',
      6: '..............AA',
      7: '.............AaA',
      8: '............A.AA',
    },
    colours: { H: '#8d5524', h: '#c68642', A: '#868e96', a: '#a5d8ff' },
  },
  astronaut: {
    rows: { 1: '.....HHHHHH.....', 2: '....HhhhhhhH....', 3: '....HhhhhhhH....', 4: '....HHHHHHHH....' },
    colours: { H: '#f1f3f5', h: '#74c0fc' },
  },
  explorer: {
    rows: { 2: '......HHHH......', 3: '.....hhhhhh.....', 4: '....HHHHHHHH....', 7: 'aa..............', 8: 'Aa..............' },
    colours: { H: '#c9a66b', h: '#6b4f2a', A: '#e9ecef', a: '#d4a373' },
  },
  engineer: {
    rows: { 6: '....A.A..A.A....', 7: 'a...............', 8: 'aa..............', 9: '.a..............' },
    colours: { A: '#343a40', a: '#ced4da' },
  },
  painter: {
    rows: { 2: '.......H........', 3: '.....HHHHHH.....', 4: '....HHHHHHHH....', 6: '...............A', 7: '..............a.', 8: '.............a..' },
    colours: { H: '#a61e4d', A: '#fab005', a: '#8d5524' },
  },
  builder: {
    rows: { 2: '......HHHH......', 3: '.....HHhhHH.....', 4: '....HHHHHHHH....' },
    colours: { H: '#ffe066', h: '#f8f9fa' },
  },
  inspector: {
    rows: { 6: '....A.A..A.A....', 7: 'AA..............', 8: 'aa..............', 9: 'aa..............' },
    colours: { A: '#4dabf7', a: '#f8f9fa' },
  },
  plain: { rows: {}, colours: {} },
}

const EYE = '#1b1b1b'
const BRIM = '#212529'

function darken(hex: string, by = 0.35): string {
  const n = Number.parseInt(hex.slice(1), 16)
  const ch = (shift: number) => Math.round(((n >> shift) & 255) * (1 - by))
  return `#${[16, 8, 0].map(s => ch(s).toString(16).padStart(2, '0')).join('')}`
}

/** The crab's cells: [x, y, colour] for every drawn pixel. */
export function cellsOf(costume: Costume, colour: string, status: AgentRunStatus, tick: number) {
  const frame = status === 'running' ? FRAMES[Math.floor(tick / 3) % 2 ? 1 : 0] : status === 'failed' ? FRAMES[1] : FRAMES[0]
  const eye = status === 'failed' ? '#fa5252' : status === 'stopped' ? darken(colour) : EYE
  const grid: (string | undefined)[][] = Array.from({ length: H }, () => Array<string | undefined>(W))
  const put = (x: number, y: number, c: string | undefined) => {
    const row = grid[y]
    if (row && x >= 0 && x < W) row[x] = c
  }
  frame.forEach((row, y) =>
    row.split('').forEach((c, x) => {
      if (c === 'B') put(x, y, colour)
      else if (c === 'K') put(x, y, eye)
    }),
  )
  const look = COSTUMES[costume]
  for (const [key, row] of Object.entries(look.rows)) {
    const y = Number(key)
    if (!Number.isInteger(y) || y < 0 || y >= H) continue
    row.split('').forEach((c, x) => {
      if (c !== '.') put(x, y, c === 'K' ? BRIM : look.colours[c])
    })
  }
  const cells: [number, number, string][] = []
  grid.forEach((row, y) => row.forEach((c, x) => c && cells.push([x, y, c])))
  return cells
}

/** The SVG markup for one crab, SCALE_X by SCALE_Y CSS px per cell. */
export function crabSvg(costume: Costume, colour: string, status: AgentRunStatus, tick: number): string {
  const rects = cellsOf(costume, colour, status, tick)
    .map(([x, y, c]) => `<rect x="${x}" y="${y}" width="1" height="1" fill="${c}"/>`)
    .join('')
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W * SCALE_X}" height="${H * SCALE_Y}" preserveAspectRatio="none" shape-rendering="crispEdges">${rects}</svg>`
}

/** The terminal's crab: one short line in the crab's colour. */
export function crabText(status: AgentRunStatus, tick: number): string {
  if (status === 'done') return '\\(^,^)/'
  if (status === 'failed') return '/(x,x)\\'
  if (status === 'stopped') return ' (-,-) '
  return Math.floor(tick / 3) % 2 ? '/(°,°)\\' : '\\(°,°)/'
}

export const SPRITE = { width: W * SCALE_X, height: H * SCALE_Y }
