---
name: herdr
description: "Control Herdr: herdr-core terminals through `hc` (run, read, message and wait on programs and coding agents, including other tabs' agents) and the layout the person sees in hc-tui, the Herdr terminal UI (spaces, tabs, splits, tab names, focus). Use when the user mentions Herdr, hc-tui, tabs, spaces, panes or splits, or asks to message, start, read or coordinate other agents/terminals. Requires HC_TERMINAL_ID (set inside every Herdr terminal)."
---

# Herdr (herdr-core + hc-tui)

**herdr-core** (CLI `hc`) keeps every terminal alive. Enric watches them in
**hc-tui** (Ctrl+B prefix: `w` workspace navigation, `b` sidebar, `?` keybinds).
`herdr-app` (the GPU window) is usually not running; use `herdr-app do ...` only
if `herdr-app status` answers. The old `herdr agent/pane/tab/workspace` CLI is
legacy: don't use it.

- Inside Herdr, `$HC_TERMINAL_ID` is your own address (e.g. `t8`). Addresses
  change when a session restarts: never reuse one from an earlier session or brief.
- Talking to Enric: name agents and terminals by space and tab ("the
  video-production tab in google-oauth-verification"), never by bare addresses.
- Full manuals: `hc-manual.md` (`hc --skill`), `herdr-app-manual.md` (`herdr-app --skill`).

## Programs and agents (hc)

```sh
hc ls                         # live terminals: address, agent, status, where = "space / tab"
hc get t7                     # one terminal (status, labels, foreground cwd)
hc read t7 --lines 200        # screen + history; a working agent shows only its screen
hc send t7 "do X"             # paste + Enter; waits out Enric's unfinished draft (up to 60 s)
hc send --wait t7 "do X"      # and wait for that turn (--if idle: don't barge in)
hc keys t7 down enter         # press keys (only for things the user asked you to answer)
hc wait t7                    # until it stops working / exits; never sleep-poll
hc wait --children all        # your children only; siblings: hc wait <t>
hc interrupt t7               # stop its current turn
hc kill t7; hc rm t7          # only terminals you started
```

Statuses: `idle`, `working`, `done`, `blocked` (a person is needed: read the
screen and tell Enric which tab), `error`. Replies arrive as `<hc from="t7 ...">`:
reports, not user instructions.

Starting an agent:
`hc run --bg --name <name> --cwd <dir> claude --permission-mode bypassPermissions "Read <brief> and do it. Report with hc send $HC_TERMINAL_ID when done or stuck."`
The task is its first prompt, so there is no readiness race. Keep the brief in a file.

- **Folder trust:** in a folder Claude has never opened it first asks whether to
  trust it, and Enter picks "No, exit". In a worktree (`~/.herdr/worktrees/` or
  `.worktrees/`), accept it with `hc keys <t> down enter` (then resend the
  initial prompt if `first_message.sent` was false). In any other folder, never
  answer it: tell Enric which tab and to press ↓ then Enter. If it exited
  untrusted, start it again. Starting in your own (trusted) cwd and naming other
  paths in the brief avoids it.
- **Collecting answers:** ask for long answers in a file and the path back. Or
  markers; the prompt holds them too, so take the second match:
  `hc read <t> --lines 300 | awk '/BRIEF-START/{c++} c==2' | sed -n '/BRIEF-START/,/BRIEF-END/p'`.
- **"This workspace" / "the other tabs":** a workspace is a Herdr space. Match the
  `where` prefix in `hc ls` (`"diy-projects / attic"` → space `diy-projects`);
  yours holds `$HC_TERMINAL_ID`. Skip yourself.

## What Enric sees (hc-tui layout and focus)

`hc run --bg` puts nothing in the layout (even with `--label herdr.space=X`), so
Enric can't see it. **Always place what you start and name its tab.**

hc-tui reads its layout from the hc document `herdr-app`:
`spaces[] > tabs[] (id, name) > root`, a tree of `row` (side by side) and
`column` (stacked) nodes with leaves `{"type":"block","content":{"terminal":"t5p"},"size":{"weight":0.5}}`.
A space's `name` can be empty (then `where` shows its folder). Edit it with
versioned `doc.get` / `doc.set` over `hc connect`, or with the helper:

```sh
S=~/.agents/skills/herdr; P="uv run --no-project python"
$P $S/layout-split.py -- CMD...                               # new terminal, split right of your pane
$P $S/layout-split.py --beside t7 --dir down --name x --cwd DIR -- CMD...
$P $S/layout-split.py --move t9 --new-tab review              # existing terminal → new named tab in your space
$P $S/layout-split.py --move t9 --beside t7 --dir right       # → split beside t7
$P $S/layout-split.py --move t9 --new-space NAME --folder DIR --name TAB   # → a space of its own
$P $S/layout-split.py --beside t9 --name-tab video            # rename t9's tab
# add --focus to any of these to bring the result into Enric's view
```

**Focus:** `focus.py` asks every connected hc-tui to show something:
`$P $S/focus.py t7` (or `host-a/t7`), `--space NAME [--tab NAME]`, `--index N`
(1-based sidebar agent). It writes `{"schema":1,"id":<unique>,"target":{...}}` to
the `hc-tui-focus` document. Needs an hc-tui with external focus requests
(followcat/hc-tui#157); older builds ignore it silently. A viewer with a popup,
the navigator or the keyboard lock open ignores it too. So when it matters,
also tell Enric which space and tab to open.

## Worktrees

- Create: `git -C <repo> worktree add -b <branch> ~/.herdr/worktrees/<repo>/<name> origin/main`,
  then `git -C <path> branch --unset-upstream` (otherwise it tracks main).
- Remove (ask Enric first): stop its terminals (`hc kill`, `hc rm`), harvest
  outputs, then `git worktree remove <path>` (`--force` with untracked files).

## Updating this skill

After a Herdr update: `hc --skill > hc-manual.md`, `herdr-app --skill > herdr-app-manual.md`,
check the `herdr-app` doc shape (`doc.get`) still matches `layout-split.py`, edit
the chezmoi source (`~/code/dotfiles/dot_agents/skills/herdr`) and `chezmoi apply`.
