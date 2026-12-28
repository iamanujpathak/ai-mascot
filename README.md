# Busy Spark

A small pixel mascot on every AI chat box, acting out what *that* chat is doing. Inspired by [busy-clawd](https://github.com/samyin999/busy-clawd), for more than one tool.

![Claude, Antigravity and Copilot, each thinking, working, asking, celebrating and asleep](docs/mascots.png)

| Tool | Mascot | Where it stands | How it gets there |
|---|---|---|---|
| **Claude Code**, app and terminal | a clay block on four legs | on the message box | a native mod: no extra process |
| **Claude Code** panel in VS Code | the same | in a band above the message box | the same mod |
| **Copilot Chat** in VS Code, side bar or editor | a pilot with goggles | on the chat box | an extension and the companion |
| **Antigravity**, app and IDE | a small robot with Antigravity's arch in its faceplate | on the chat box | a plugin and the companion |

## Install

Needs Python 3.10 or newer, as `python` in the PATH. Pick what you use:

```powershell
python scripts/install.py --claude --vscode --antigravity
```

`--all` takes all three, `--dry-run` only says what it would do, and `--uninstall` takes it out again. Then restart the apps that were open.

- **Claude Code** has to be 2.1.334 or newer. In the terminal, type `/tui fullscreen` if you don't see it.
- **Copilot** needs `chat.useHooks` to be on, as it is unless you or your organization turned it off.

## What it does

It thinks under a bubble, types commands, swaps a red line for a green one, reads, browses and writes. It squashes a pile of pages when the conversation is compacted, holds up a **?** when Claude waits for you, hops when it is done, and falls asleep on its keyboard when you are out of usage. A mini comes for each subagent, with a paper plane. While it waits it has six small things to do, and after five minutes it naps.

**Click** it for a wave, and again for hearts. On Copilot and Antigravity, **rest the pointer** on it to see whose chat it is, **drag** it along the box, and **right-click** for hats or to send it away. In Claude Code, that is `/mascot hat wizard`, `/mascot off` and `/mascot on`.

All of them move even if animations are turned off on your computer (in Windows 11: **Settings → Accessibility → Visual effects → Animation effects**), so there is nothing to change there. In Claude Code, `/mascot still` has it hold still and `/mascot move` lets it go again.

## Which chat is whose

- Each **tool** has its own character.
- Each **chat** has its own scarf colour, the same one every time.
- A mascot only ever acts out its own chat. In Claude Code the app itself sees to that. Copilot and Antigravity don't say which chat is in which box, so the companion goes by what you could see yourself: the chat's title over the box, or that you pressed Enter in it. If neither tells, the mascot just stands there. It never guesses.

## How light it is

Claude Code draws its own: nothing else runs. For the others a companion runs, in plain Python with nothing to install. It comes with your first message, not with the computer, and leaves when the apps are closed or after 30 quiet minutes. Measured with both apps open: 0.4% of one core at rest, 1.0 to 1.6% with both working, about 20 MB. It finds the chat box through Windows' accessibility interface, which has the app keep that information up to date and costs the app a little too.

Prefer to have it there from the start? Set `busySpark.startWithEditor`.

## Privacy

Hooks tell only the *kind* of each step: which event, which sort of tool, which chat. What was written, file names and commands are never passed on, and a test holds that. Copilot's newer engine tells its hooks too little, so there the companion reads on in the log that Copilot keeps of a chat (`~/.copilot/session-state`), and takes only the type of each line and the tool's name from it. The companion listens on this computer only, for whoever can read a key in your home folder. For the name tag and for linking, it reads chat *titles* from the apps' own lists. Nothing goes over the network.

## Good to know

- The companion is for Windows only so far. The Claude Code mod runs anywhere.
- VS Code has a pet of its own (`/vscode-pet`), and Claude's panel there draws a Clawd. The companion's mascot steps aside for the first.
- To support another app, add how its chat box is marked to `SITES` in `companion/busy_spark/finder.py`. `python -m busy_spark --look`, run in `companion`, says what is found.

## Working on it

```
plugin/              the Claude Code mod
  hooks/cast.ts        who there is: outlines, colours, hats, scarves
  hooks/engine.ts      draws one moment of one mascot. All animations are in here
  hooks/mind.ts        what it makes of what Claude does
companion/           the overlay for Copilot and Antigravity
  hook.py              what their hooks run
  busy_spark/          acts: what a hook means · chats: what each chat does · finder: where the boxes are
                       follow: Copilot's own log · linker: which box shows which chat
                       player: which picture · stage: the windows
vscode-extension/    brings Copilot's hooks and the companion along
```

```powershell
node tools/build.mjs                 # after a change to cast.ts or engine.ts (Node 22.18 or newer)
node tools/contact-sheet.mjs out.svg # every act on one page
python tools/preview.py out.png      # large pictures of everyone
python -m unittest discover tests
claude plugin validate --strict plugin
claude plugin test plugin
```

Fan-made, and not made or endorsed by Anthropic, Google or GitHub. Their names belong to them.
