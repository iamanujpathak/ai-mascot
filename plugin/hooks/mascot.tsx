import type { ClientModule } from 'claude-code'

import type { Doing } from '../types'
import { toCells } from './cells.ts'
import { draw, HEIGHT, HOME, WIDTH } from './engine.ts'
import type { Rect } from './engine.ts'
import { Life } from './life.ts'

type Props = { doing: Doing; scarf: string; hat?: string; isTerminal: boolean; isStill?: boolean }

/** Our pixels to a character cell, as sizes are given in those: two screen pixels each on the desktop. */
export const PER_COLUMN = 4
export const PER_ROW = 9
const lives = new WeakMap<object, { life: Life; props: Props }>()
const nowIn = (): number => Date.now() / 1000

/**
 * It moves even where the computer's animations are off: many turn those off for speed, and whoever installs a mascot wants to
 * see it move. `/mascot still` is there for everybody else.
 */
const Mascot: ClientModule<Props, Rect[]> = (props, surface) => {
  const { Box, Text } = surface.elements
  let mine = lives.get(surface)
  const picture = (): Rect[] => {
    const own = lives.get(surface)
    if (own === undefined) return []
    return draw({ ...own.life.scene(nowIn()), tool: 'claude', scarf: own.props.scarf, ...(own.props.hat !== undefined && { hat: own.props.hat }), isStill: own.props.isStill === true })
  }

  if (mine === undefined) {
    const fresh = { life: new Life(nowIn(), props.doing), props }
    mine = fresh
    lives.set(surface, fresh)
    let drawn = ''
    surface.every(100, () => {
      // With nothing to do in a window nobody looks at, it holds still.
      if (drawn !== '' && !surface.isWindowFocused && fresh.life.isResting) return
      const parts = picture()
      const key = JSON.stringify(parts)
      if (key === drawn) return
      drawn = key
      surface.setState(parts)
    })
    surface.onPointer(event => {
      if (event.type === 'leave') fresh.life.gaze = 0
      else {
        const x = (event.fine?.x ?? event.x + 0.5) * PER_COLUMN
        const y = (event.fine?.y ?? event.y + 0.5) * PER_ROW
        fresh.life.gaze = x < HOME + 4 ? -1 : x > HOME + 12 ? 1 : 0
        if (event.type === 'down' && x > HOME - 4 && x < HOME + 20 && y > HEIGHT - 18) fresh.life.click(nowIn())
      }
    })
  } else {
    mine.props = props
    mine.life.hear(props.doing, nowIn())
  }
  const parts = surface.state ?? picture()

  if (props.isTerminal) {
    return (
      <Box flexDirection="column">
        {toCells(parts).map(row => (
          <Box height={1}>
            {row.map(({ text, ...colors }) => (
              <Text {...colors}>{text}</Text>
            ))}
          </Box>
        ))}
      </Box>
    )
  }

  // A hair more than its size, or the edges of two boxes come apart where the screen is scaled.
  return (
    <Box width={WIDTH / PER_COLUMN} height={HEIGHT / PER_ROW}>
      {parts.map(([x, y, across, down, color]) => (
        <Box position="absolute" left={x / PER_COLUMN} top={y / PER_ROW} width={across / PER_COLUMN + 0.003} height={down / PER_ROW + 0.001} backgroundColor={color} />
      ))}
    </Box>
  )
}

export default Mascot
