/** An act as one SVG that plays by itself, for a surface that can show a picture and nothing livelier. */
import { draw, HEIGHT, LASTS, LOOP, WIDTH } from './engine.ts'
import type { Act, Mini, Rect } from './engine.ts'
import type { Tool } from './cast.ts'

const FPS = 8
const pathsOf = (rects: readonly Rect[]): string => {
  const byColor = new Map<string, string>()
  for (const [x, y, w, h, color] of rects) byColor.set(color, `${byColor.get(color) ?? ''}M${x} ${y}h${w}v${h}h-${w}z`)
  return [...byColor].map(([color, d]) => `<path fill="${color}" d="${d}"/>`).join('')
}

export function film(tool: Tool, act: Act, options: { scarf?: string; hat?: string; minis?: number; isStill?: boolean } = {}): string {
  // All the pastimes would make too long a file: here it only looks round and blinks.
  const lasts = act === 'idle' ? 8 : LOOP[act]
  const isOnce = LASTS[act] !== undefined
  const { minis = 0, ...worn } = options
  const count = options.isStill === true ? 1 : Math.round(lasts * FPS)
  const pictures: { body: string; from: number }[] = []
  for (let i = 0; i < count; i += 1) {
    const t = i / FPS
    const team: Mini[] = Array.from({ length: minis }, (_, n) => ({ id: String(n), age: 2 + t + n * 0.3 }))
    const body = pathsOf(draw({ tool, act, t, clock: t, minis: team, ...worn }))
    if (pictures.at(-1)?.body !== body) pictures.push({ body, from: i })
  }
  const frames = pictures.map(({ body, from }, i) => {
    if (pictures.length === 1) return `<g>${body}</g>`
    const to = pictures[i + 1]?.from ?? count
    const cut = (n: number): string => String(Math.round((n / count) * 10000) / 10000)
    const [values, times] = from === 0 ? ['inline;none', `0;${cut(to)}`] : to === count ? ['none;inline', `0;${cut(from)}`] : ['none;inline;none', `0;${cut(from)};${cut(to)}`]
    return `<g display="${from === 0 ? 'inline' : 'none'}">${body}<animate attributeName="display" values="${values}" keyTimes="${times}" calcMode="discrete" dur="${lasts}s" ${isOnce ? 'fill="freeze"' : 'repeatCount="indefinite"'}/></g>`
  })

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${WIDTH * 2}" height="${HEIGHT * 2}" viewBox="0 0 ${WIDTH} ${HEIGHT}" shape-rendering="crispEdges">${frames.join('')}</svg>`
}
