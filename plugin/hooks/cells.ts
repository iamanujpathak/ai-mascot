/** The same picture for a terminal, which only has characters: four dots to each, two across and two down. */
import { HEIGHT, WIDTH } from './engine.ts'
import type { Rect } from './engine.ts'

export type Run = { text: string; color?: string; backgroundColor?: string }
/** Pixels to a character. */
const [ACROSS, DOWN] = [4, 9]
export const COLUMNS = WIDTH / ACROSS
export const ROWS = HEIGHT / DOWN
/** By which quarters are filled: top left 1, top right 2, bottom left 4, bottom right 8. */
const QUARTERS = ' ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█'

export function toCells(rects: readonly Rect[]): Run[][] {
  const grid: (string | undefined)[] = new Array(WIDTH * HEIGHT)
  for (const [x, y, w, h, color] of rects) for (let j = y; j < y + h; j += 1) for (let i = x; i < x + w; i += 1) grid[j * WIDTH + i] = color
  /** The colour most of a quarter has, or nothing if most of it is empty. */
  const quarter = (x: number, y: number, h: number): string | undefined => {
    const count = new Map<string | undefined, number>()
    for (let j = y; j < y + h; j += 1) for (let i = x; i < x + 2; i += 1) count.set(grid[j * WIDTH + i], (count.get(grid[j * WIDTH + i]) ?? 0) + 1)
    return [...count].sort((a, b) => b[1] - a[1])[0]?.[0]
  }

  return Array.from({ length: ROWS }, (_, row) => {
    const runs: Run[] = []
    for (let col = 0; col < COLUMNS; col += 1) {
      const [x, y] = [col * ACROSS, row * DOWN]
      const four = [quarter(x, y, 4), quarter(x + 2, y, 4), quarter(x, y + 4, 5), quarter(x + 2, y + 4, 5)]
      const colors = [...new Set(four.filter(color => color !== undefined))]
      const color = colors[0]
      const back = four.includes(undefined) ? undefined : colors[1]
      const mask = four.reduce<number>((sum, own, i) => sum + (own !== undefined && (back === undefined || own === color) ? 1 << i : 0), 0)
      const run: Run = { text: QUARTERS[mask] as string, ...(color !== undefined && { color }), ...(back !== undefined && { backgroundColor: back }) }
      const last = runs.at(-1)
      if (last !== undefined && last.color === run.color && last.backgroundColor === run.backgroundColor) last.text += run.text
      else runs.push(run)
    }
    return runs
  })
}
