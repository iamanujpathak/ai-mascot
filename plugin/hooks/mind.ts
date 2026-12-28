/** What the mascot makes of what happens in its chat. Plain values in, plain values out. */
import type { ActName, Doing } from '../types'

export type News =
  | { is: 'asked' }
  | { is: 'begins' }
  | { is: 'streams'; act: ActName }
  | { is: 'tool'; id: string; act: ActName }
  | { is: 'toolOver'; id: string }
  | { is: 'waits'; isWaiting: boolean }
  | { is: 'compacts'; isOver: boolean }
  | { is: 'agent'; id: string; isOver: boolean }
  | { is: 'failed'; isOutOfUsage: boolean }
  | { is: 'ends'; how: 'answer' | 'refusal' | 'error' | 'aborted' }
  | { is: 'startsOver' }

export type Mind = {
  isBusy: boolean
  isWaiting: boolean
  isCompacting: boolean
  /** What it writes or thinks between tools. */
  stream: ActName
  /** Tools under way. The newest one shows. */
  tools: readonly (readonly [id: string, act: ActName])[]
  agents: readonly string[]
  /** What stays after a response: a moment of joy, or trouble. */
  after: ActName
}
export const FRESH: Mind = { isBusy: false, isWaiting: false, isCompacting: false, stream: 'thinking', tools: [], agents: [], after: 'idle' }

/** Which screen a tool gets, by its name alone. Anything unknown is thought about. */
export function actForTool(tool: string): ActName {
  if (/^(Edit|Write|MultiEdit|NotebookEdit)$/.test(tool)) return 'editing'
  if (/^(Bash|PowerShell|BashOutput|KillShell|Monitor)$/.test(tool)) return 'command'
  if (/^(Read|Grep|Glob|LS|NotebookRead|ToolSearch|LSP)$/.test(tool)) return 'reading'
  if (/^Web/.test(tool) || /^mcp__.*(browser|chrome|playwright|fetch|navigate)/i.test(tool)) return 'web'
  if (/^AskUserQuestion$|^ExitPlanMode$/.test(tool)) return 'waiting'
  if (/^mcp__.*(read|get|list|search|query|find)/i.test(tool)) return 'reading'
  return 'thinking'
}

export function takesIn(mind: Mind, news: News): Mind {
  switch (news.is) {
    case 'asked':
    case 'begins':
      return { ...mind, isBusy: true, isWaiting: false, stream: 'thinking', tools: [], after: 'idle' }
    // Loaded in the middle of a response it never heard that begin, but this says as much.
    case 'streams':
      return mind.isBusy && mind.stream === news.act ? mind : { ...mind, isBusy: true, stream: news.act }
    case 'tool':
      return { ...mind, isBusy: true, isWaiting: false, tools: [...mind.tools.filter(([id]) => id !== news.id), [news.id, news.act]] }
    case 'toolOver':
      return { ...mind, stream: 'thinking', tools: mind.tools.filter(([id]) => id !== news.id) }
    case 'waits':
      return mind.isWaiting === news.isWaiting ? mind : { ...mind, isWaiting: news.isWaiting }
    case 'compacts':
      return { ...mind, isCompacting: !news.isOver }
    case 'agent': {
      const others = mind.agents.filter(id => id !== news.id)
      return { ...mind, agents: news.isOver ? others : mind.agents.includes(news.id) ? mind.agents : [...others, news.id] }
    }
    case 'failed':
      return { ...mind, after: news.isOutOfUsage ? 'spent' : 'error' }
    case 'ends': {
      const after = mind.after !== 'idle' ? mind.after : news.how === 'answer' ? 'done' : news.how === 'aborted' ? 'idle' : 'error'
      return { ...mind, isBusy: false, isWaiting: false, tools: [], stream: 'thinking', after }
    }
    case 'startsOver':
      return FRESH
  }
}

/** Which of it all shows. That you are waited for comes before anything else. */
export function actOf(mind: Mind): ActName {
  if (mind.isWaiting) return 'waiting'
  if (mind.isCompacting) return 'compacting'
  if (!mind.isBusy) return mind.after
  return mind.tools.at(-1)?.[1] ?? mind.stream
}

export function doingOf(mind: Mind, last: Doing): Doing {
  const act = actOf(mind)
  const isSame = act === last.act
  if (isSame && mind.agents.length === last.minis.length && mind.agents.every((id, i) => id === last.minis[i])) return last

  return { act, turn: isSame ? last.turn : last.turn + 1, minis: [...mind.agents] }
}
