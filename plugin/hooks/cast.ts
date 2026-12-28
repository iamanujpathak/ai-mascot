/**
 * Who there is: one character per tool, each with its own outline and colour, so a glance says whose chat this is.
 * A sprite is rows of letters; `INKS` says what a letter is painted with. `E` marks an eye.
 */

export type Tool = 'claude' | 'gemini' | 'copilot'
export const TOOLS: readonly Tool[] = ['claude', 'gemini', 'copilot']

export type Character = {
  label: string
  /** 16 wide. The last `legs` rows are feet, which stay on the ground while the body bobs. */
  body: readonly string[]
  legs: number
  mini: readonly string[]
  inks: Readonly<Record<string, string>>
  eye: string
  /** What is behind an eye, painted when it is shut. */
  lid: string
  hand: string
  /** Where its hands go, if not right beside a body as wide as the picture. */
  arms?: readonly [left: number, right: number]
  /** The row the scarf goes round, and the first and last column of it. */
  scarf: readonly [row: number, from: number, to: number]
  /** How far down the brim of a hat comes: hats are drawn with their brim in row 3. */
  brim: number
  /** The plain colour of the tool, for name tags. */
  tint: string
}

export const CAST: Readonly<Record<Tool, Character>> = {
  // A squat clay block with little arms and four legs.
  claude: {
    label: 'Claude',
    body: [
      '..CCCCCCCCCCCC..',
      '..CCCCCCCCCCCC..',
      '..CCECCCCCCECC..',
      '..CCECCCCCCECC..',
      'CCCCCCCCCCCCCCCC',
      'CCCCCCCCCCCCCCCC',
      '..CCCCCCCCCCCC..',
      '..DDDDDDDDDDDD..',
      '...C.C....C.C...',
      '...C.C....C.C...',
    ],
    legs: 2,
    mini: ['.CCCCCC.', '.CECCEC.', 'CCCCCCCC', '.CCCCCC.', '.C.CC.C.'],
    inks: { C: '#d97757', D: '#c4633f' },
    eye: '#1f1e1d',
    lid: '#a84f30',
    hand: '#d97757',
    scarf: [6, 2, 13],
    brim: -4,
    tint: '#d97757',
  },
  // A little robot with Antigravity's arch in its faceplate.
  gemini: {
    label: 'Antigravity',
    body: [
      '.......CC.......',
      '......CCCC......',
      '.....CCBBCC.....',
      '....CCBBBBCC....',
      '...CCBBBBBBCC...',
      '...CCDDDDDDCC...',
      '...CDDEDDDECC...',
      '...CCDDDDDDCC...',
      '....CCBBBBCC....',
      'BB..CCBBBBCC..BB',
      '.B..CCBBBBCC..B.',
      '...CCBBBBBBCC...',
      '....BB....BB....',
      '....BB....BB....',
    ],
    legs: 2,
    mini: ['...CC...', '..CCCC..', '.CCBBCC.', '..CDDD..', '..CDEEC.', '..CCCC..', '..BB..BB.'],
    inks: { C: '#b9a8ff', B: '#7869dc', D: '#28304c' },
    eye: '#8ce9ff',
    lid: '#c4b8ff',
    hand: '#8ce9ff',
    arms: [-1, 15],
    scarf: [11, 3, 12],
    brim: -2,
    tint: '#9488f2',
  },
  // A pilot's helmet: goggles pushed up, and bright eyes behind a dark visor.
  copilot: {
    label: 'Copilot',
    body: [
      '..WWWWW..WWWWW..',
      '.WLLLLLWWLLLLLW.',
      '.WLSLLLWWLSLLLW.',
      'PWLLLLLWWLLLLLWP',
      'PPWWWWWPPWWWWWPP',
      'PPVVVVVVVVVVVVPP',
      'PPVVVEVVVVEVVVPP',
      'PPVVVEVVVVEVVVPP',
      '.PPVVVVVVVVVVPP.',
      '..PPPPPPPPPPPP..',
      '...PP......PP...',
    ],
    legs: 1,
    mini: ['.LLWWLL.', 'PWWPPWWP', 'PVEVVEVP', 'PVVVVVVP', '.PP..PP.'],
    inks: { W: '#d5dbe6', L: '#4cc2ff', S: '#e8f8ff', P: '#7d6bf0', V: '#1c1f3b' },
    eye: '#7ff0cb',
    lid: '#3a6f6b',
    hand: '#7d6bf0',
    scarf: [9, 2, 13],
    brim: -4,
    tint: '#8b7cf6',
  },
}

/** What a chat's own scarf may be made of. Two chats side by side are told apart by it. */
export const SCARVES: readonly string[] = ['#f2bd4b', '#4fc38a', '#e5534b', '#5aa9f8', '#f27fb2', '#a5d64c', '#e9edf5', '#b18cf5']

/** The same scarf for a chat every time: its id decides. Kept in step with `scarf_for` in companion/busy_spark/acts.py. */
export const scarfFor = (id: string): string => {
  let sum = 0
  for (let i = 0; i < id.length; i += 1) sum = (sum * 31 + id.charCodeAt(i)) >>> 0

  return SCARVES[sum % SCARVES.length] as string
}

type Hat = { label: string; rows: readonly string[]; inks: Readonly<Record<string, string>> }
/** Four rows, sixteen wide, the brim last. */
export const HATS: Readonly<Record<string, Hat>> = {
  wizard: { label: 'Wizard hat', rows: ['.......VV.......', '......VYVV......', '.....VVVVVV.....', '...DVYVVVVYVD...'], inks: { V: '#7c3aed', Y: '#fde047', D: '#5b21b6' } },
  pirate: { label: 'Pirate hat', rows: ['................', '.....KKWWKK.....', '....KKKWWKKK....', '...RRRYYYYRRR...'], inks: { K: '#2b3242', W: '#f8fafc', R: '#dc2626', Y: '#f59e0b' } },
  crown: { label: 'Crown', rows: ['................', '....Y..YY..Y....', '....YYYRBYYY....', '....OOOOOOOO....'], inks: { Y: '#fde047', O: '#f59e0b', R: '#ef4444', B: '#38bdf8' } },
  santa: { label: 'Santa hat', rows: ['..........WW....', '......RRRRWW....', '....RRRRRR......', '...WWWWWWWWWW...'], inks: { R: '#dc2626', W: '#f8fafc' } },
  chef: { label: 'Chef hat', rows: ['.....WWWWWW.....', '....WWWWWWWW....', '....WWWWWWWW....', '.....GGGGGG.....'], inks: { W: '#f8fafc', G: '#b6c2d1' } },
  cap: { label: 'Cap', rows: ['................', '................', '....BBBWBBBB....', '....BBBBBBBBDDD.'], inks: { B: '#38bdf8', W: '#ffffff', D: '#0369a1' } },
  party: { label: 'Party hat', rows: ['.......Y........', '.......PP.......', '......BYBP......', '.....PVPVPV.....'], inks: { Y: '#fde047', P: '#ec4899', B: '#38bdf8', V: '#a855f7' } },
  beanie: { label: 'Beanie', rows: ['.......PP.......', '.....RRPPRR.....', '....RPRRPRRR....', '....DDDDDDDD....'], inks: { P: '#fb7185', R: '#e11d48', D: '#9f1239' } },
  nightcap: { label: 'Nightcap', rows: ['................', '...........YY...', '.....BBBBBBYY...', '....WWWWWWWW....'], inks: { B: '#4f46e5', W: '#dbe2ff', Y: '#fef08a' } },
}
