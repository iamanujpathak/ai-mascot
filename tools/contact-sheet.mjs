// node tools/contact-sheet.mjs <out.svg>: every act of every character on one page, to look over.
import { writeFileSync } from 'node:fs'
import { TOOLS, HATS, SCARVES } from '../plugin/hooks/cast.ts'
import { ACTS, HEIGHT, LOOP, WIDTH, draw } from '../plugin/hooks/engine.ts'

const AT = { idle: 13.8, sleep: 2.6, wave: 0.6, love: 0.8, thinking: 0.9, command: 2.7, reading: 1.2, editing: 2, web: 1.7, writing: 2.8, compacting: 0.9, waiting: 0.2, done: 0.9, error: 1, spent: 3 }
const cells = []
ACTS.forEach((act, row) => TOOLS.forEach((tool, col) => cells.push([col, row, { tool, act, t: AT[act], clock: AT[act], scarf: SCARVES[(row + col) % 8], minis: act === 'thinking' ? [{ id: 'a', age: 3.1 }, { id: 'b', age: 2 }, { id: 'c', age: 1 }] : [], plane: act === 'thinking' ? 0.5 : undefined }])))
Object.keys(HATS).forEach((hat, i) => cells.push([3 + Math.floor(i / 3) * 0, i, { tool: TOOLS[i % 3], act: 'idle', t: 0.2, clock: 0.2, hat, scarf: SCARVES[i % 8] }]))
const [w, h] = [WIDTH + 4, HEIGHT + 4]
const rects = cells.flatMap(([col, row, scene]) => [`<rect x="${col * w}" y="${row * h + HEIGHT}" width="${WIDTH}" height="1" fill="#444"/>`, ...draw(scene).map(([x, y, rw, rh, color]) => `<rect x="${col * w + x}" y="${row * h + y}" width="${rw}" height="${rh}" fill="${color}"/>`)])
writeFileSync(process.argv[2], `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w * 4} ${h * ACTS.length}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#1b1d21"/>${rects.join('')}</svg>`)
console.log('frames per loop', Object.entries(LOOP).map(([k, v]) => `${k}:${v * 10}`).join(' '))
