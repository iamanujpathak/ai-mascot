// node tools/build.mjs: films every act for the overlay, into companion/busy_spark/assets/frames.json.gz.
// Run it after a change to cast.ts or engine.ts. tests/test_assets.py says so if you forget.
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { CAST, HATS, SCARVES, TOOLS } from '../plugin/hooks/cast.ts'
import { ACTS, HEIGHT, HOME, LASTS, LOOP, MINI_AT, WIDTH, drawTeam, shoot } from '../plugin/hooks/engine.ts'

const FPS = 10
/** Stands for the chat's own scarf, which is only known when it is played. */
const SCARF = '#010203'
const colors = [SCARF]
const inkOf = color => (colors.includes(color) ? colors.indexOf(color) : colors.push(color) - 1)
const flat = rects => rects.flatMap(([x, y, w, h, color]) => [x, y, w, h, inkOf(color)])

/** Many moments look the same: each picture is kept once, and a film is a list of their numbers. */
const pictures = []
const known = new Map()
const keep = picture => {
  const key = JSON.stringify(picture)
  if (!known.has(key)) known.set(key, pictures.push(picture) - 1)
  return known.get(key)
}

const films = {}
const minis = {}
for (const tool of TOOLS) {
  films[tool] = {}
  for (const act of ACTS)
    films[tool][act] = Array.from({ length: Math.round(LOOP[act] * FPS) }, (_, i) => {
      const { rects, hat } = shoot({ tool, act, t: i / FPS, clock: i / FPS, scarf: SCARF })
      return keep([hat, ...flat(rects)])
    })
  // One mini in the first place, for the overlay to move along: how it comes, works and goes.
  const film = (from, to, make) => Array.from({ length: Math.round((to - from) * FPS) }, (_, i) => keep([null, ...flat(drawTeam({ tool, act: 'idle', t: 0, minis: [make(from + i / FPS)] }))]))
  minis[tool] = { comes: film(0, 0.6, age => ({ id: 'a', age })), works: film(0.6, 4.6, age => ({ id: 'a', age })), goes: film(0, 1, leaving => ({ id: 'a', age: 2, leaving })) }
}
const hats = Object.fromEntries(Object.entries(HATS).map(([name, { label, rows, inks }]) => [name, { label, rects: flat(rows.flatMap((row, y) => [...row].flatMap((ink, x) => (inks[ink] === undefined ? [] : [[x, y, 1, 1, inks[ink]]])))) }]))
const source = createHash('sha256').update(['cast.ts', 'engine.ts'].map(name => readFileSync(new URL(`../plugin/hooks/${name}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n')).join('')).digest('hex')
const out = new URL('../companion/busy_spark/assets/', import.meta.url)
mkdirSync(out, { recursive: true })
const json = JSON.stringify({ source, fps: FPS, width: WIDTH, height: HEIGHT, home: HOME, miniAt: MINI_AT, lasts: LASTS, scarves: SCARVES, cast: Object.fromEntries(TOOLS.map(tool => [tool, { label: CAST[tool].label, tint: CAST[tool].tint }])), colors, pictures, films, minis, hats })
writeFileSync(new URL('frames.json.gz', out), gzipSync(json, { level: 9 }))
console.log(`${pictures.length} pictures, ${(json.length / 1024).toFixed(0)} KB, ${(gzipSync(json, { level: 9 }).length / 1024).toFixed(0)} KB packed`)
