import { expect, test } from 'claude-code/testing'

import { scarfFor } from './cast.ts'
import { ACTS, draw, HEIGHT, LOOP, WIDTH } from './engine.ts'
import { film } from './film.ts'
import { Life } from './life.ts'
import { actForTool, actOf, FRESH, takesIn } from './mind.ts'
import type { News } from './mind.ts'

const after = (...news: News[]): string => actOf(news.reduce(takesIn, FRESH))

test('every act of everyone stays inside the picture', () => {
  for (const tool of ['claude', 'gemini', 'copilot'] as const)
    for (const act of ACTS)
      for (let t = 0; t < LOOP[act]; t += 0.35)
        if (draw({ tool, act, t, clock: t, hat: 'wizard', scarf: '#ffffff', minis: [{ id: 'a', age: t }] }).some(([x, y, w, h]) => x < 0 || y < 0 || x + w > WIDTH || y + h > HEIGHT)) throw new Error(`${tool} ${act} at ${t}`)
})

test('a film is never larger than an Svg may be', () => {
  for (const act of ACTS) expect(film('claude', act, { hat: 'wizard', scarf: '#ffffff', minis: 3 }).length < 131072).toBe(true)
})

test('a response, from beginning to end', () => {
  expect(after({ is: 'asked' })).toBe('thinking')
  expect(after({ is: 'begins' }, { is: 'tool', id: '1', act: 'command' })).toBe('command')
  expect(after({ is: 'begins' }, { is: 'tool', id: '1', act: 'command' }, { is: 'tool', id: '2', act: 'editing' }, { is: 'toolOver', id: '2' })).toBe('command')
  expect(after({ is: 'begins' }, { is: 'tool', id: '1', act: 'command' }, { is: 'waits', isWaiting: true })).toBe('waiting')
  expect(after({ is: 'begins' }, { is: 'ends', how: 'answer' })).toBe('done')
  expect(after({ is: 'begins' }, { is: 'ends', how: 'aborted' })).toBe('idle')
  expect(after({ is: 'begins' }, { is: 'failed', isOutOfUsage: true }, { is: 'ends', how: 'error' })).toBe('spent')
  expect(after({ is: 'failed', isOutOfUsage: true }, { is: 'asked' })).toBe('thinking')
  // Loaded in the middle of one.
  expect(after({ is: 'streams', act: 'writing' })).toBe('writing')
})

test('tools get their screens', () => {
  expect(actForTool('Bash')).toBe('command')
  expect(actForTool('Edit')).toBe('editing')
  expect(actForTool('Grep')).toBe('reading')
  expect(actForTool('WebSearch')).toBe('web')
  expect(actForTool('mcp__chrome__navigate')).toBe('web')
})

test('it celebrates once, waits, and falls asleep', () => {
  const life = new Life(0, { act: 'done', turn: 1, minis: [] })
  expect(life.scene(1).act).toBe('done')
  expect(life.scene(5).act).toBe('idle')
  expect(life.scene(400).act).toBe('sleep')
  life.click(401)
  expect(life.scene(401.2).act).toBe('wave')
  life.click(402)
  expect(life.scene(402.2).act).toBe('love')
})

test('the screen of a quick tool stays long enough to be seen', () => {
  const life = new Life(0, { act: 'thinking', turn: 1, minis: [] })
  life.hear({ act: 'reading', turn: 2, minis: [] }, 1)
  life.hear({ act: 'thinking', turn: 3, minis: [] }, 1.1)
  expect(life.scene(2.5).act).toBe('reading')
  expect(life.scene(3.1).act).toBe('thinking')
  // But not when there is something you should know.
  life.hear({ act: 'command', turn: 4, minis: [] }, 4)
  life.hear({ act: 'waiting', turn: 5, minis: [] }, 4.1)
  expect(life.scene(4.2).act).toBe('waiting')
})

test('a mini comes with each agent and leaves with it', () => {
  const life = new Life(0, { act: 'thinking', turn: 1, minis: ['a', 'b'] })
  expect(life.scene(1).minis?.length).toBe(2)
  life.hear({ act: 'thinking', turn: 1, minis: ['b'] }, 2)
  expect(life.scene(2.5).minis?.length).toBe(2)
  expect(life.scene(4).minis?.map(({ id }) => id)).toEqual(['b'])
})

for (const surface of ['desktop', 'terminal'] as const)
  test(`stands on the message box and acts out a tool call: ${surface}`, async ($, on) => {
    on('command.register', () => ({ value: { command: 'mascot' } }))
    on('session.start', (_, e) => ({ cwd: e.cwd }))
    on('session.id', () => ({ value: 'chat-1' }))
    on('store.get', () => ({ value: undefined }))
    let finish = (): void => undefined
    const isOver = new Promise<void>(done => {
      finish = done
    })
    on('tool.call', async () => {
      await isOver
      return { result: {} }
    })
    await $.session.start({ cwd: '/', surface, isInteractive: true })
    const ui = await $.ui.mount({ plugin: 'busy-spark', component: 'BesidePrompt', requestId: 'beside', surface, props: { maxColumns: 4, floatRows: 20, floatColumns: 90, isWorking: false, view: {} } } as never)
    const props = async (): Promise<{ doing: { act: string }; scarf: string }> => ((await ui.find({ type: 'Client' } as never)) as unknown as { props: { props: { doing: { act: string }; scarf: string } } }).props.props
    expect((await props()).doing.act).toBe('idle')
    expect((await props()).scarf).toBe(scarfFor('chat-1'))
    const call = $.tool.call({ tool: 'Bash', command: 'ls' })
    // The kit draws again after what a person does; this came from elsewhere.
    await ui.redraw()
    expect((await props()).doing.act).toBe('command')
    const his = ui as unknown as { advance: (ms: number) => Promise<void>; drawn: (scope: { in: string }) => Promise<unknown> }
    await his.advance(400)
    // The glass of its screen, whatever it is made of.
    expect(JSON.stringify(await his.drawn({ in: 'mascot' }))).toContain('#11151c')
    finish()
    await call
    await ui.unmount()
  })

test('moves and answers a click, even where the computer has animations off', async ($, on) => {
  on('command.register', () => ({ value: { command: 'mascot' } }))
  on('session.id', () => ({ value: 'chat-3' }))
  const mounted = await $.ui.mount({ plugin: 'busy-spark', component: 'BesidePrompt', requestId: 'beside', surface: 'desktop', props: { maxColumns: 4, floatRows: 20, floatColumns: 90, isWorking: false, view: {} } } as never)
  const ui = mounted as unknown as { advance: (ms: number) => Promise<void>; drawn: (scope: { in: string }) => Promise<unknown>; setMotionReduced: (is: boolean) => Promise<void>; pointer: (event: object) => Promise<void>; unmount: () => Promise<void> }
  await ui.setMotionReduced(true)
  const look = async (): Promise<string> => JSON.stringify(await ui.drawn({ in: 'mascot' }))
  /** How many different pictures there are to see in so many tenths of a second. */
  const seen = async (tenths: number): Promise<number> => {
    const pictures = new Set<string>()
    for (let i = 0; i < tenths; i += 1) {
      for (const from = Date.now(); Date.now() - from < 100; );
      await ui.advance(100)
      pictures.add(await look())
    }
    return pictures.size
  }
  // It waves as it turns up, and then only breathes.
  expect((await seen(17)) > 3).toBe(true)
  const before = await look()
  await ui.pointer({ type: 'down', x: 10, y: 3, button: 'left' })
  await ui.pointer({ type: 'up', x: 10, y: 3, button: 'left' })
  expect((await seen(5)) > 2).toBe(true)
  expect((await look()) === before).toBe(false)
  await ui.unmount()
})

test('in VS Code a picture that moves stands above the message box', async ($, on) => {
  on('command.register', () => ({ value: { command: 'mascot' } }))
  on('session.id', () => ({ value: 'chat-2' }))
  const ui = await $.ui.mount({ plugin: 'busy-spark', component: 'AbovePrompt', requestId: 'above-prompt', surface: 'vscode', props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 10, bodyColumns: 80, scroll: { offset: 0, bodyRows: 10 }, view: {} } } as never)
  expect(JSON.stringify(await ui.find({ type: 'Svg' } as never))).toContain('<animate')
  await ui.unmount()
})
