/** One mascot on the screen: what it was told, and what it does by itself in between. */
import type { Doing } from '../types'
import { LASTS } from './engine.ts'
import type { Act, Mini, Scene } from './engine.ts'

const SLEEPS_AFTER = 300
const GONE_AFTER = 1
/** Many a tool is done in a moment. Its screen stays a little, or nobody would see it. */
const LINGERS = 2
const SCREENS: readonly Act[] = ['command', 'reading', 'editing', 'web']
const BETWEEN: readonly Act[] = ['thinking', 'writing']

export class Life {
  private act: Act = 'idle'
  private since: number
  private turn = -1
  /** What it turns to once the screen it is at has been there for long enough. */
  private next: Act | undefined
  private greeting: { act: 'wave' | 'love'; since: number } | undefined
  private lastClick = -9
  private plane = -9
  private quietSince: number
  private minis: { id: string; came: number; left?: number }[] = []
  gaze: -1 | 0 | 1 = 0

  constructor(now: number, doing: Doing) {
    this.since = now
    this.quietSince = now
    // Says hello as it turns up, if there is nothing to do.
    if (doing.act === 'idle') this.greeting = { act: 'wave', since: now }
    this.hear(doing, now)
  }

  get isResting(): boolean {
    return this.act === 'idle' && this.greeting === undefined && this.minis.length === 0
  }

  hear(doing: Doing, now: number): void {
    if (doing.turn !== this.turn) {
      this.turn = doing.turn
      if (SCREENS.includes(this.act) && BETWEEN.includes(doing.act) && now - this.since < LINGERS) this.next = doing.act
      else this.begin(doing.act, now)
    }
    for (const mini of this.minis) if (mini.left === undefined && !doing.minis.includes(mini.id)) mini.left = now
    for (const id of doing.minis) {
      if (this.minis.some(mini => mini.id === id && mini.left === undefined)) continue
      this.minis.push({ id, came: now })
      this.plane = now
    }
  }

  private begin(act: Act, now: number): void {
    this.act = act
    this.next = undefined
    this.since = now
    this.quietSince = now
    if (act !== 'idle') this.greeting = undefined
  }

  /** A click gets a wave, and a second one soon after, hearts. */
  click(now: number): void {
    this.greeting = { act: now - this.lastClick < 1.5 ? 'love' : 'wave', since: now }
    this.lastClick = now
    this.quietSince = now
  }

  scene(now: number): Omit<Scene, 'tool'> {
    this.minis = this.minis.filter(({ left }) => left === undefined || now - left < GONE_AFTER)
    if (this.greeting !== undefined && now - this.greeting.since > (LASTS[this.greeting.act] ?? 0)) this.greeting = undefined
    if (this.next !== undefined && now - this.since >= LINGERS) this.begin(this.next, now)
    const lasts = LASTS[this.act]
    if (lasts !== undefined && now - this.since > lasts) this.begin('idle', now)
    const isAsleep = this.act === 'idle' && now - this.quietSince > SLEEPS_AFTER
    const minis: Mini[] = this.minis.map(({ id, came, left }) => ({ id, age: now - came, ...(left !== undefined && { leaving: now - left }) }))
    const shown = this.greeting ?? { act: isAsleep ? ('sleep' as const) : this.act, since: isAsleep ? this.quietSince + SLEEPS_AFTER : this.since }

    return { act: shown.act, t: now - shown.since, clock: now - this.quietSince, minis, gaze: this.gaze, ...(now - this.plane < 1.3 && { plane: now - this.plane }) }
  }
}
