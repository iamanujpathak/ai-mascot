/** What the mascot is shown as doing. The same words as `Act` in hooks/engine.ts. */
export type ActName =
  | 'idle' | 'sleep' | 'wave' | 'love'
  | 'thinking' | 'command' | 'reading' | 'editing' | 'web' | 'writing'
  | 'compacting' | 'waiting' | 'done' | 'error' | 'spent'

/** Everything the drawing is told: never a word of what was written, or a file's name. */
export type Doing = {
  act: ActName
  /** One more each time an act begins, so that the same one twice in a row starts over. */
  turn: number
  /** The ids of the subagents at work, oldest first. */
  minis: string[]
}
export type Look = {
  hat: string | null
  isOff: boolean
  /** Holds still, because somebody asked it to. */
  isStill?: boolean
}

declare module 'claude-code' {
  interface PluginState {
    'busy-spark': { doing: Shaped<Doing>; look: Shaped<Look> }
  }
}
