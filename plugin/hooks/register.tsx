import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Doing, Look } from '../types'
import { HATS, scarfFor } from './cast.ts'
import { HEIGHT, WIDTH } from './engine.ts'
import { film } from './film.ts'
import { actForTool, doingOf, FRESH, takesIn } from './mind.ts'
import type { News } from './mind.ts'

const isLook = (value: unknown): value is Look => typeof value === 'object' && value !== null && 'isOff' in value
const doing = atom({ plugin: 'busy-spark', key: 'doing' } as const, { act: 'idle', turn: 0, minis: [] } as Doing, { shape: 'doing-1' })
const look = atom({ plugin: 'busy-spark', key: 'look' } as const, { hat: null, isOff: false } as Look, { shape: 'look-1' })

const COLUMNS = WIDTH / 4
const ROWS = HEIGHT / 9
const FROM_RIGHT = 3
const HELP = `/mascot hat ${Object.keys(HATS).join('|')}|none, /mascot still, /mascot move, /mascot off, /mascot on`

let mind = FRESH
/** Nothing here may ever get in the way of Claude, so what goes wrong with the mascot stays with it. */
function report($: EngineInterface, news: News): void {
  const before = mind
  mind = takesIn(mind, news)
  if (mind !== before) void update($, doing, last => doingOf(mind, last)).catch(() => undefined)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'mascot', description: 'Dress the mascot, or send it away', argumentHint: 'hat <name> | still | move | off | on', immediate: true }).catch(() => undefined)
    const kept = await $.store.get('look').catch(() => undefined)
    if (isLook(kept)) await update($, look, () => kept).catch(() => undefined)
    // After a reload it does not know what was under way, and will soon hear of it again.
    await update($, doing, last => doingOf(mind, last)).catch(() => undefined)

    return next(e)
  })
  on('session.load', async ($, e, next) => {
    const done = await next(e)
    if (done.skip === undefined) report($, { is: 'startsOver' })

    return done
  })

  on('command.run', { command: 'mascot' }, async ($, e) => {
    const [word = '', name = ''] = e.args.trim().toLowerCase().split(/\s+/)
    const now = await read($, look)
    const hat = word === 'hat' ? name : word
    const wanted: Look | undefined = word === 'off' ? { ...now, isOff: true } : word === 'on' ? { ...now, isOff: false } : word === 'still' || word === 'move' ? { ...now, isOff: false, isStill: word === 'still' } : hat === 'none' ? { ...now, hat: null, isOff: false } : hat in HATS ? { ...now, hat, isOff: false } : undefined
    if (wanted === undefined) return { text: HELP }
    await update($, look, () => wanted)
    await $.store.set('look', wanted).catch(() => undefined)

    return { text: wanted.isOff ? 'The mascot is gone. /mascot on brings it back.' : word === 'still' ? 'The mascot holds still. /mascot move has it move again.' : word === 'move' ? 'The mascot moves.' : wanted.hat === null ? 'The mascot is here.' : `The mascot wears: ${HATS[wanted.hat]?.label}.` }
  })

  // ---- What Claude does. Only the kind of each thing is looked at, never what it says. ----
  on('prompt.submit', ($, e, next) => {
    report($, { is: 'asked' })

    return next(e)
  })
  on('turn.start', ($, e, next) => {
    report($, e.agentId === undefined ? { is: 'begins' } : { is: 'agent', id: e.agentId, isOver: false })

    return next(e)
  })
  on('turn.step', async function* ($, e, next) {
    for await (const piece of next(e)) {
      if (e.agentId === undefined) {
        if (piece.kind === 'thinking') report($, { is: 'streams', act: 'thinking' })
        else if (piece.kind === 'text') report($, { is: 'streams', act: 'writing' })
        else if (piece.kind === 'tool') report($, { is: 'streams', act: actForTool(piece.name) })
      }
      yield piece
    }
  })
  on('tool.call', async ($, e, next) => {
    if (e.agentId !== undefined) return next(e)
    report($, { is: 'tool', id: e.tool_use_id, act: actForTool(e.tool) })
    try {
      return await next(e)
    } finally {
      report($, { is: 'toolOver', id: e.tool_use_id })
    }
  })
  on('session.state', ($, e, next) => {
    report($, { is: 'waits', isWaiting: e.status === 'waiting' && e.waitingFor !== 'worker request' })

    return next(e)
  })
  on('session.compact', { trigger: ['manual', 'auto', 'plugin'] }, async ($, e, next) => {
    if (e.agentId !== undefined) return next(e)
    report($, { is: 'compacts', isOver: false })
    try {
      return await next(e)
    } finally {
      report($, { is: 'compacts', isOver: true })
    }
  })
  on('classic.StopFailure', ($, e, next) => {
    if (e.agent_id === undefined) report($, { is: 'failed', isOutOfUsage: e.error === 'rate_limit' || e.error === 'billing_error' })

    return next(e)
  })
  on('turn.complete', ($, e, next) => {
    report($, e.agentId === undefined ? { is: 'ends', how: e.reason } : { is: 'agent', id: e.agentId, isOver: true })

    return next(e)
  })

  // ---- Where it stands: on the top edge of the message box, near its right end. ----
  on('ui.render', { component: 'BesidePrompt' }, async ($, e, next) => {
    if (e.surface !== 'desktop' && e.surface !== 'terminal') return next(e)
    const { hat, isOff, isStill } = await read($, look)
    if (isOff || e.props.floatColumns < COLUMNS + FROM_RIGHT || e.props.floatRows < ROWS) return next(e)
    const [now, id] = await Promise.all([read($, doing), $.session.id()])
    const { Box, Client } = $.ui.resolve(e)

    return (
      <Box width={0} height={0}>
        <Box position="absolute" anchor="above" right={FROM_RIGHT} bottom={0} width={COLUMNS} height={ROWS}>
          <Client key="mascot" module="./mascot.tsx" width={COLUMNS} height={ROWS} props={{ doing: now, scarf: scarfFor(id), ...(hat !== null && { hat }), isTerminal: e.surface === 'terminal', ...(isStill === true && { isStill }) }} />
        </Box>
      </Box>
    )
  })
  // VS Code's chat panel has no place beside the message box, only a band above it, and shows pictures. An SVG moves there.
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.surface !== 'vscode' || e.props.hasSurvey) return next(e)
    const { hat, isOff, isStill } = await read($, look)
    if (isOff) return next(e)
    const [now, id] = await Promise.all([read($, doing), $.session.id()])
    const { Box, Svg } = $.ui.resolve(e)

    return (
      <Box justifyContent="flex-end">
        <Svg source={film('claude', now.act, { scarf: scarfFor(id), ...(hat !== null && { hat }), minis: now.minis.length, ...(isStill === true && { isStill }) })} alt={`Claude: ${now.act}`} width={WIDTH * 2} height={HEIGHT * 2} />
      </Box>
    )
  })
}
