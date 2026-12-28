/**
 * Draws one moment of one mascot, as flat rectangles. No DOM, no Node, no clock of its own: the same input is always the same
 * picture, so the mod can draw it live, `tools/build.mjs` can film it for the overlay, and tests can look at it.
 */
import { CAST, HATS } from './cast.ts'
import type { Tool } from './cast.ts'

/** x, y, width, height, colour. */
export type Rect = readonly [number, number, number, number, string]
export type Act =
  | 'idle' | 'sleep' | 'wave' | 'love'
  | 'thinking' | 'command' | 'reading' | 'editing' | 'web' | 'writing'
  | 'compacting' | 'waiting' | 'done' | 'error' | 'spent'
export const ACTS: readonly Act[] = ['idle', 'sleep', 'wave', 'love', 'thinking', 'command', 'reading', 'editing', 'web', 'writing', 'compacting', 'waiting', 'done', 'error', 'spent']
export type Mini = { id: string; /** Seconds since it came. */ age: number; /** Seconds since it was told to go. */ leaving?: number }
export type Scene = {
  tool: Tool
  act: Act
  /** Seconds since this act began. */
  t: number
  /** Seconds on a clock that never starts over: blinking and pastimes go by it. */
  clock?: number
  scarf?: string
  hat?: string
  minis?: readonly Mini[]
  /** Seconds since a paper plane was thrown to the newest mini. */
  plane?: number
  /** Where the pointer is, when it is near: -1 left, 0 on it, 1 right. */
  gaze?: -1 | 0 | 1
  isStill?: boolean
}

export const WIDTH = 72
export const HEIGHT = 36
/** Where the mascot stands, and where its screen does. */
export const HOME = 35
const DESK = 54
export const MINI_AT: readonly number[] = [24, 13, 2]
/** How long the acts that end by themselves take, in seconds. */
export const LASTS: Readonly<Partial<Record<Act, number>>> = { done: 2.6, wave: 1.6, love: 1.8, error: 4 }
/** How long one round of an act is, for whoever films it. The idle one shows every pastime once. */
export const LOOP: Readonly<Record<Act, number>> = { idle: 72, sleep: 4, wave: 1.6, love: 1.8, thinking: 2.4, command: 3.2, reading: 4, editing: 3.2, web: 4, writing: 4, compacting: 3, waiting: 2.4, done: 2.6, error: 4, spent: 4 }

const PAPER = '#f1ede4'
const LINE = '#aab2bd'
const SCREEN = '#11151c'
const FRAME = '#5b6472'
const GREEN = '#57d18a'
const RED = '#ef5f5f'
const GOLD = '#f2bd4b'
const BLUE = '#6aabf1'
const WHITE = '#ffffff'

/** The picture being drawn: one colour to a pixel, so that nothing overlaps when it is cut into rectangles. */
class Canvas {
  readonly cells: (string | undefined)[] = new Array(WIDTH * HEIGHT)
  put(x: number, y: number, color: string | undefined): void {
    const [col, row] = [Math.round(x), Math.round(y)]
    if (color !== undefined && col >= 0 && col < WIDTH && row >= 0 && row < HEIGHT) this.cells[row * WIDTH + col] = color
  }
  box(x: number, y: number, w: number, h: number, color: string): void {
    for (let j = 0; j < Math.round(h); j += 1) for (let i = 0; i < Math.round(w); i += 1) this.put(Math.round(x) + i, Math.round(y) + j, color)
  }
  art(x: number, y: number, rows: readonly string[], inks: Readonly<Record<string, string>>): void {
    rows.forEach((row, j) => [...row].forEach((ink, i) => this.put(x + i, y + j, inks[ink])))
  }
  /** Runs along a row, then equal runs under each other, as one rectangle each. */
  rects(): Rect[] {
    const done: [number, number, number, number, string][] = []
    let above = new Map<string, [number, number, number, number, string]>()
    for (let y = 0; y < HEIGHT; y += 1) {
      const here = new Map<string, [number, number, number, number, string]>()
      for (let x = 0; x < WIDTH; ) {
        const color = this.cells[y * WIDTH + x]
        let end = x + 1
        while (end < WIDTH && this.cells[y * WIDTH + end] === color) end += 1
        if (color !== undefined) {
          const key = `${x} ${end} ${color}`
          const over = above.get(key)
          if (over === undefined) {
            const rect: [number, number, number, number, string] = [x, y, end - x, 1, color]
            done.push(rect)
            here.set(key, rect)
          } else {
            over[3] += 1
            here.set(key, over)
          }
        }
        x = end
      }
      above = here
    }

    return done
  }
}

type Eyes = 'open' | 'shut' | 'happy' | 'cross' | 'left' | 'right' | 'down' | 'up' | 'wide'
type Pose = { x: number; y: number; dip: number; eyes: Eyes; hat?: string | undefined; hands?: readonly [left: number, right: number] | undefined }

const between = (t: number, from: number, to: number): boolean => t >= from && t < to
/** 0 before, 1 after, and evenly in between. */
const along = (t: number, from: number, to: number): number => Math.max(0, Math.min(1, (t - from) / (to - from)))
/** How high a hop is by then: up and down again once in `lasts`. */
const hop = (t: number, starts: number, lasts: number, high: number): number => (between(t, starts, starts + lasts) ? Math.round(Math.sin(((t - starts) / lasts) * Math.PI) * high) : 0)

function drawEyes(c: Canvas, tool: Tool, x: number, y: number, eyes: Eyes): void {
  const { body, eye, lid } = CAST[tool]
  const top = body.findIndex(row => row.includes('E'))
  const row = body[top] as string
  const places = [row.indexOf('E'), row.lastIndexOf('E')]
  for (const [side, at] of places.entries()) {
    const [ex, ey] = [x + at, y + top]
    if (eyes === 'shut') {
      c.box(ex - (side === 0 ? 1 : 0), ey + 1, 2, 1, lid)
    } else if (eyes === 'happy') {
      c.put(ex - 1, ey + 1, eye)
      c.put(ex, ey, eye)
      c.put(ex + 1, ey + 1, eye)
    } else if (eyes === 'cross') {
      for (const [dx, dy] of [[-1, -1], [1, -1], [0, 0], [-1, 1], [1, 1]] as const) c.put(ex + dx, ey + dy, eye)
    } else if (eyes === 'wide') {
      c.box(ex - (side === 0 ? 1 : 0), ey, 2, 2, eye)
    } else {
      const [dx, dy] = { open: [0, 0], left: [-1, 0], right: [1, 0], down: [0, 1], up: [0, -1] }[eyes] as [number, number]
      c.box(ex + dx, ey + dy, 1, 2, eye)
    }
  }
}

/** The mascot, its feet at `y` above the ground and its body `dip` pixels into them. */
function drawBody(c: Canvas, { tool, scarf }: Scene, { x, y, dip, eyes, hat, hands }: Pose): void {
  const who = CAST[tool]
  const top = HEIGHT - who.body.length - y
  const split = who.body.length - who.legs
  const inkAt = (ink: string, i: number, j: number): string | undefined => {
    if (ink === '.') return undefined
    const letter = ink === 'E' ? ((who.body[j] as string)[i - 1] as string) : ink
    return who.inks[letter]
  }
  for (let j = split; j < who.body.length; j += 1) [...(who.body[j] as string)].forEach((ink, i) => c.put(x + i, top + j, inkAt(ink, i, j)))
  for (let j = 0; j < split; j += 1) [...(who.body[j] as string)].forEach((ink, i) => c.put(x + i, top + j + dip, inkAt(ink, i, j)))
  drawEyes(c, tool, x, top + dip, eyes)
  if (scarf !== undefined) {
    const [row, from, to] = who.scarf
    c.box(x + from, top + row + dip, to - from + 1, 1, scarf)
    c.box(x + from + 1, top + row + dip + 1, 2, 2, scarf)
  }
  const worn = hat === undefined ? undefined : HATS[hat]
  if (worn !== undefined) c.art(x, top + dip + who.brim, worn.rows, worn.inks)
  if (hands !== undefined) {
    const middle = top + Math.floor(split / 2) + dip
    const [left, right] = who.arms ?? [-2, 16]
    c.box(x + left, middle - hands[0], 2, 2, who.hand)
    c.box(x + right, middle - hands[1], 2, 2, who.hand)
  }
}

const drawMini = (c: Canvas, tool: Tool, x: number, y: number, isShut: boolean, isHappy: boolean): void => {
  const who = CAST[tool]
  who.mini.forEach((row, j) =>
    [...row].forEach((ink, i) => {
      if (ink === '.') return
      c.put(x + i, y + j, ink === 'E' ? (isShut || isHappy ? who.lid : who.eye) : who.inks[ink])
    }),
  )
}

// ---- What it works at ----

/** A small monitor on a foot. What is on it is up to `show`, given its top left corner: 14 by 9 pixels. */
function drawScreen(c: Canvas, show: (x: number, y: number) => void, glass = SCREEN): void {
  const top = HEIGHT - 14
  c.box(DESK, top, 16, 11, FRAME)
  c.box(DESK + 1, top + 1, 14, 9, glass)
  show(DESK + 1, top + 1)
  c.box(DESK + 6, top + 11, 4, 2, FRAME)
  c.box(DESK + 3, top + 13, 10, 1, FRAME)
}
const LENGTHS = [9, 6, 11, 4, 8, 10, 5, 7]

const SCREENS: Partial<Record<Act, (c: Canvas, t: number) => void>> = {
  // A command is typed, runs, and says something back.
  command: (c, t) =>
    drawScreen(c, (x, y) => {
      const r = t % 3.2
      const typed = Math.round(along(r, 0, 1.2) * 7)
      c.put(x + 1, y + 1, GREEN)
      c.put(x + 2, y + 2, GREEN)
      c.put(x + 1, y + 3, GREEN)
      c.box(x + 4, y + 2, typed, 1, PAPER)
      if (Math.floor(r * 4) % 2 === 0) c.box(x + 4 + typed, y + 1, 1, 3, GREEN)
      const said = Math.floor(along(r, 1.4, 2.6) * 3)
      for (let i = 0; i < said; i += 1) c.box(x + 1, y + 5 + i, LENGTHS[i] as number, 1, i === 2 ? GREEN : LINE)
    }),
  // The red line goes, a green one takes its place.
  editing: (c, t) =>
    drawScreen(c, (x, y) => {
      const r = t % 3.2
      const line = Math.floor(t / 3.2) % 3
      for (let i = 0; i < 4; i += 1) if (i !== 1) c.box(x + 1 + (i % 2) * 2, y + 1 + i * 2, LENGTHS[(i + line) % 8] as number, 1, LINE)
      const red = 1 - along(r, 0.6, 1.3)
      const green = along(r, 1.4, 2.4)
      if (red > 0) c.box(x + 1, y + 3, 11 * red, 1, RED)
      if (green > 0) c.box(x + 1, y + 3, 10 * green, 1, GREEN)
    }),
  // A marked line moves down a page.
  reading: (c, t) =>
    drawScreen(
      c,
      (x, y) => {
        const at = Math.floor(t * 1.0) % 4
        for (let i = 0; i < 4; i += 1) {
          if (i === at) c.box(x, y + i * 2, 14, 3, '#ffe08a')
          c.box(x + 1, y + 1 + i * 2, LENGTHS[i] as number, 1, i === at ? '#6b5a1e' : LINE)
        }
      },
      PAPER,
    ),
  // A page loads, then scrolls by.
  web: (c, t) =>
    drawScreen(
      c,
      (x, y) => {
        const r = t % 4
        c.box(x, y, 14, 2, '#cfd6e0')
        c.put(x + 1, y, RED)
        c.put(x + 3, y, GOLD)
        c.put(x + 5, y, GREEN)
        c.box(x, y + 1, 14 * along(r, 0, 1), 1, BLUE)
        if (r < 1) return
        const up = Math.round(along(r, 1.8, 3.6) * 6)
        const rows: readonly (readonly [number, number, number, number, string])[] = [[1, 3, 6, 3, BLUE], [8, 3, 5, 1, LINE], [8, 5, 4, 1, LINE], [1, 8, 11, 1, LINE], [1, 10, 9, 1, LINE], [1, 12, 12, 2, '#9ad6b4']]
        for (const [i, j, w, h, color] of rows) for (let k = 0; k < h; k += 1) if (between(j + k - up, 3, 9)) c.box(x + i, y + j + k - up, w, 1, color)
      },
      PAPER,
    ),
  // A page fills up, line by line.
  writing: (c, t) =>
    drawScreen(
      c,
      (x, y) => {
        const lines = ((t % 4) / 3.4) * 4
        for (let i = 0; i < 4; i += 1) c.box(x + 1, y + 1 + i * 2, (LENGTHS[i + 2] as number) * along(lines, i, i + 1), 1, '#4a5160')
      },
      PAPER,
    ),
  error: (c, t) =>
    drawScreen(c, (x, y) => {
      if (t > 0.3 && Math.floor(t * 3) % 4 === 3) return
      for (let i = 0; i < 6; i += 1) {
        c.box(x + 4 + i, y + 1 + i, 1, 1, RED)
        c.box(x + 9 - i, y + 1 + i, 1, 1, RED)
      }
    }),
  // Asleep on the keyboard, the letter z fills the screen, and a clock stands by.
  spent: (c, t) =>
    drawScreen(c, (x, y) => {
      const count = Math.floor((t % 4) * 2.4)
      for (let i = 0; i < Math.min(count, 6); i += 1) {
        const [zx, zy] = [x + 1 + (i % 3) * 4, y + 1 + Math.floor(i / 3) * 4]
        c.box(zx, zy, 3, 1, LINE)
        c.put(zx + 1, zy + 1, LINE)
        c.box(zx, zy + 2, 3, 1, LINE)
      }
    }),
}

function drawBubble(c: Canvas, x: number, y: number, w: number, h: number, color = PAPER): void {
  c.box(x + 1, y, w - 2, h, color)
  c.box(x, y + 1, w, h - 2, color)
}

const HEART = ['.R.R.', 'RRRRR', 'RRRRR', '.RRR.', '..R..']
const drawSpark = (c: Canvas, x: number, y: number, isLarge: boolean, color: string): void => {
  c.put(x, y, color)
  if (!isLarge) return
  c.put(x - 1, y, color)
  c.put(x + 1, y, color)
  c.put(x, y - 1, color)
  c.put(x, y + 1, color)
}
const drawZ = (c: Canvas, x: number, y: number, isLarge: boolean): void => {
  const w = isLarge ? 4 : 3
  c.box(x, y, w, 1, '#a9b8d6')
  for (let i = 1; i < w - 1; i += 1) c.put(x + w - 1 - i, y + i, '#a9b8d6')
  c.box(x, y + w - 1, w, 1, '#a9b8d6')
}

// ---- What it does while it waits ----

/** One every twelve seconds, and each one starts and ends with the mascot just standing there. */
const PASTIMES: readonly ((c: Canvas, r: number, pose: Pose) => void)[] = [
  // Looks round.
  (_c, r, pose) => {
    pose.eyes = between(r, 1, 2.2) ? 'left' : between(r, 2.4, 3.6) ? 'right' : pose.eyes
  },
  // A butterfly comes by.
  (c, r, pose) => {
    const p = along(r, 0.5, 6.5)
    if (p <= 0 || p >= 1) return
    const x = Math.round(68 - p * 66)
    const y = Math.round(9 + Math.sin(p * 16) * 4)
    const isOpen = Math.floor(r * 6) % 2 === 0
    c.put(x, y, '#3b3f4a')
    c.box(x - (isOpen ? 2 : 1), y - 1, isOpen ? 2 : 1, 2, '#f7a8d0')
    c.box(x + 1, y - 1, isOpen ? 2 : 1, 2, '#f7a8d0')
    pose.eyes = x > pose.x + 10 ? 'right' : x < pose.x + 5 ? 'left' : 'up'
  },
  // Two happy hops.
  (_c, r, pose) => {
    pose.y = hop(r, 1, 0.5, 4) + hop(r, 1.6, 0.5, 4)
    if (between(r, 0.9, 2.6)) pose.eyes = 'happy'
  },
  // Something warm to drink.
  (c, r, pose) => {
    if (!between(r, 0.6, 6)) return
    const isSipping = between(r, 2, 2.8) || between(r, 4, 4.8)
    const [x, y] = [pose.x + 17, HEIGHT - (isSipping ? 9 : 6)]
    c.box(x, y, 4, 4, WHITE)
    c.box(x, y, 4, 1, '#7a4a2b')
    c.box(x + 4, y + 1, 1, 2, WHITE)
    if (isSipping) pose.eyes = 'shut'
    else for (let i = 0; i < 2; i += 1) c.put(x + 1 + i * 2 - (Math.floor(r * 3 + i) % 2), y - 2 - (Math.floor(r * 4 + i * 2) % 3), '#cfd6e0')
  },
  // Kicks a ball up, over and over.
  (c, r, pose) => {
    if (!between(r, 0.6, 5.4)) return
    const s = (r - 0.6) % 1.2
    const high = Math.sin((s / 1.2) * Math.PI) * 13
    c.box(pose.x + 18, HEIGHT - 3 - high, 3, 3, RED)
    c.put(pose.x + 19, HEIGHT - 2 - high, WHITE)
    pose.eyes = high > 7 ? 'up' : 'right'
    if (s < 0.2) pose.dip = 1
  },
  // Nods off, and starts up again.
  (_c, r, pose) => {
    if (between(r, 1, 4)) {
      pose.eyes = 'shut'
      pose.dip = r > 2 ? 1 : 0
    }
    if (between(r, 4, 4.8)) pose.eyes = 'wide'
    pose.y = hop(r, 4, 0.3, 3)
  },
]
export const PASTIME = 12

function drawMinis(c: Canvas, scene: Scene): void {
  const minis = scene.minis ?? []
  minis.slice(0, MINI_AT.length).forEach(({ age, leaving }, i) => {
    const x = MINI_AT[i] as number
    // Pops up from behind the edge, works, and with a hop is gone again.
    const sunk = leaving === undefined ? Math.round((1 - along(age, 0, 0.4)) * 9) : Math.round(along(leaving, 0.5, 0.9) * 9) - hop(leaving, 0, 0.5, 4)
    const bob = leaving === undefined && age > 0.6 && Math.floor(age * 5 + i) % 2 === 0 ? 1 : 0
    const y = HEIGHT - 7 + sunk
    drawMini(c, scene.tool, x, y - 1, Math.floor(age * 10 + i * 13) % 37 === 0, leaving !== undefined)
    // Its laptop, from behind. The light on it blinks as it types.
    c.box(x + 1, y + 4, 6, 3, '#8a93a3')
    c.box(x, y + 6, 8, 1, FRAME)
    c.put(x + 3 + bob, y + 5, leaving === undefined ? BLUE : GREEN)
  })
  // More than fit: a dot for each.
  for (let i = MINI_AT.length; i < Math.min(minis.length, 9); i += 1) c.box(1 + (i - MINI_AT.length) * 3, HEIGHT - 11, 2, 2, CAST[scene.tool].tint)

  const { plane } = scene
  if (plane !== undefined && plane < 1.2 && minis.length > 0) {
    const to = (MINI_AT[Math.min(minis.length, MINI_AT.length) - 1] as number) + 4
    const p = plane / 1.2
    const x = Math.round(HOME - 2 + (to - HOME + 2) * p)
    const y = Math.round(HEIGHT - 14 - Math.sin(p * Math.PI) * 10 + p * 4)
    c.box(x, y, 5, 1, WHITE)
    c.box(x + 2, y - 1, 3, 1, WHITE)
    c.box(x + 2, y + 1, 2, 1, LINE)
  }
}

/** Only the minis, for whoever puts them beside a mascot that was filmed without. */
export function drawTeam(scene: Scene): Rect[] {
  const c = new Canvas()
  drawMinis(c, scene)

  return c.rects()
}

/** One moment of it all, and where the brim of a hat would go: nowhere, if the act has one of its own. */
export function shoot(scene: Scene): { rects: Rect[]; hat: readonly [x: number, y: number] | null } {
  const c = new Canvas()
  const { tool, act, isStill = false } = scene
  const t = isStill ? 1.5 : scene.t
  const clock = isStill ? 0 : (scene.clock ?? scene.t)
  const pose: Pose = { x: HOME, y: 0, dip: !isStill && Math.floor(clock * 1.25) % 2 === 1 ? 1 : 0, eyes: 'open', hat: scene.hat }
  const beat = Math.floor(t * 6) % 2

  drawMinis(c, scene)
  switch (act) {
    case 'idle': {
      const slot = Math.floor(clock / PASTIME)
      if (!isStill) PASTIMES[slot % PASTIMES.length]?.(c, clock % PASTIME, pose)
      break
    }
    case 'sleep':
      pose.eyes = 'shut'
      pose.dip = Math.floor(t) % 2
      for (let i = 0; i < 2; i += 1) {
        const p = ((t / 4 + i * 0.5) % 1)
        drawZ(c, HOME + 16 + p * 5, HEIGHT - 13 - p * 12, p > 0.5)
      }
      break
    case 'wave':
      pose.eyes = 'happy'
      pose.y = hop(t, 0, 0.4, 2)
      pose.hands = [0, 4 + (Math.floor(t * 7) % 2) * 2]
      break
    case 'love':
      pose.eyes = 'happy'
      pose.y = hop(t, 0, 0.4, 4) + hop(t, 0.5, 0.4, 3)
      for (let i = 0; i < 3; i += 1) {
        const p = along(t, i * 0.25, 1.1 + i * 0.25)
        if (p > 0 && p < 1) c.art(HOME - 3 + i * 9, HEIGHT - 15 - p * 14, HEART, { R: '#f2668b' })
      }
      break
    case 'thinking': {
      pose.eyes = t % 2.4 < 1.8 ? 'up' : 'open'
      c.box(HOME + 16, HEIGHT - 16, 2, 2, PAPER)
      c.box(HOME + 19, HEIGHT - 20, 3, 3, PAPER)
      drawBubble(c, HOME + 20, HEIGHT - 33, 15, 11)
      const lit = Math.floor(t * 2.5) % 3
      for (let i = 0; i < 3; i += 1) c.box(HOME + 23 + i * 4, HEIGHT - 28 - (i === lit ? 1 : 0), 2, 2, i === lit ? CAST[tool].tint : LINE)
      break
    }
    case 'command':
    case 'editing':
    case 'writing':
      SCREENS[act]?.(c, t)
      pose.eyes = 'right'
      pose.dip = act === 'command' ? beat : Math.floor(t * 3) % 2
      pose.hands = [0, beat]
      break
    case 'reading':
    case 'web':
      SCREENS[act]?.(c, t)
      pose.eyes = 'right'
      break
    case 'compacting': {
      // Hops on a pile of pages until it is flat.
      const r = t % 3
      const s = r % 0.6
      const jumps = Math.min(4, Math.floor(r / 0.6))
      const pile = 11 - jumps * 2 - (s > 0.5 ? 1 : 0)
      for (let j = 0; j < pile; j += 1) c.box(DESK - 1 + (j % 2), HEIGHT - 1 - j, 16, 1, j % 2 === 0 ? PAPER : LINE)
      pose.x = DESK - 1
      pose.y = pile + Math.round(Math.sin((s / 0.6) * Math.PI) * 5)
      pose.dip = s < 0.1 || s > 0.5 ? 1 : 0
      pose.eyes = s < 0.1 || s > 0.5 ? 'shut' : 'down'
      break
    }
    case 'waiting': {
      // It needs you: hops and points at the question over its head.
      pose.y = hop(t % 2.4, 0, 0.35, 3) + hop(t % 2.4, 0.45, 0.35, 3)
      pose.eyes = 'wide'
      pose.hands = [0, 4 + beat]
      const y = HEIGHT - 32 - (Math.floor(t * 2) % 2)
      drawBubble(c, HOME + 19, y, 11, 13, GOLD)
      c.box(HOME + 20, y + 12, 3, 2, GOLD)
      const ink = '#3a2a08'
      c.box(HOME + 23, y + 2, 3, 1, ink)
      c.put(HOME + 22, y + 3, ink)
      c.box(HOME + 26, y + 3, 1, 2, ink)
      c.put(HOME + 25, y + 5, ink)
      c.box(HOME + 24, y + 6, 1, 2, ink)
      c.put(HOME + 24, y + 9, ink)
      break
    }
    case 'done': {
      pose.y = hop(t, 0.1, 0.5, 6) + hop(t, 0.7, 0.5, 5)
      pose.eyes = 'happy'
      pose.dip = 0
      if (pose.y > 0) pose.hands = [4, 4]
      const colors = [GOLD, GREEN, BLUE, '#f27fb2']
      for (let i = 0; i < 8; i += 1) {
        const p = along(t, i % 2 === 0 ? 0.3 : 0.9, i % 2 === 0 ? 1.5 : 2.1)
        if (p <= 0 || p >= 1) continue
        const angle = (i / 8) * Math.PI * 2 + 0.4
        drawSpark(c, HOME + 8 + Math.cos(angle) * (9 + p * 9), HEIGHT - 14 + Math.sin(angle) * (6 + p * 7), p < 0.6, colors[i % 4] as string)
      }
      break
    }
    case 'error':
      SCREENS.error?.(c, t)
      pose.eyes = 'cross'
      if (t < 0.6 && !isStill) pose.x += Math.floor(t * 20) % 2 === 0 ? 1 : -1
      pose.dip = 1
      break
    case 'spent':
      SCREENS.spent?.(c, t)
      pose.eyes = 'shut'
      pose.dip = Math.floor(t) % 2
      pose.hat = 'nightcap'
      break
  }

  // Blinks now and then, and has eyes for a pointer that comes near.
  if (pose.eyes === 'open' && scene.gaze !== undefined && scene.gaze !== 0) pose.eyes = scene.gaze < 0 ? 'left' : 'right'
  const canBlink = pose.eyes === 'open' || pose.eyes === 'left' || pose.eyes === 'right' || pose.eyes === 'up'
  if (!isStill && canBlink && clock % 3.7 > 3.55) pose.eyes = 'shut'
  drawBody(c, scene, pose)

  const who = CAST[tool]
  return { rects: c.rects(), hat: act === 'spent' ? null : [pose.x, HEIGHT - who.body.length - pose.y + pose.dip + who.brim] }
}
export const draw = (scene: Scene): Rect[] => shoot(scene).rects
