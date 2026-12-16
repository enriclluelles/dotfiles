# Herdr local notes

Lessons learned driving agents through Herdr (herdr-core `hc` + hc-tui). The legacy
`herdr agent/pane/workspace` CLI is gone from daily use; don't follow old notes that use it.

## Starting agents

- `hc run --bg --name <name> --cwd <dir> claude --permission-mode bypassPermissions "<task>"` starts Claude Code
  with the task as its first prompt, so there is no "prompt sent before the agent was ready" race.
- A folder Claude has never opened shows the trust dialog first; Enter = "No, exit". Enric answers it (↓, Enter).
  Starting in an already-trusted folder (your own cwd) and naming other paths in the brief avoids it.
- Brief in a file, task line short: "Read <brief> and do it. Report to <your address> with hc send when done or stuck."
- The child is not in the layout (Enric can't see it in hc-tui) until you place it: `layout-split.py --move <t> --new-tab <name>`
  (or `--move <t> --new-space NAME --folder DIR`, then `--beside <t> --name-tab NAME`).

## Waiting and reading

- `hc wait <t>` blocks until it stops working; `hc wait --children all` for all your children. Never sleep-poll.
- `hc read <t> --lines 200` prints screen and history; a working agent shows only its screen, read again once it stops.
- `blocked` means a person is needed (permission or trust prompt): read the screen and tell Enric which tab.

## Collecting answers from agents

- Ask for long answers in a file and the path sent back.
- Or markers (`BRIEF-START` / `BRIEF-END`): the prompt contains them too, so take the *second* match:
  `hc read <t> --lines 300 | awk '/BRIEF-START/{c++} c==2' | sed -n '/BRIEF-START/,/BRIEF-END/p'`.

## Worktrees

- Create with git: `git -C <repo> worktree add -b <branch> ~/.herdr/worktrees/<repo>/<name> origin/main`,
  then `git -C <path> branch --unset-upstream` (otherwise it tracks main).
- Remove: stop its terminals first (`hc kill`, `hc rm`), harvest outputs, then `git worktree remove <path>`
  (`--force` with untracked files). Ask Enric before removing anything.

## Layout (hc-tui)

- Layout = hc doc `herdr-app`; edit with `layout-split.py` (split, move, rename tab). See SKILL.md.
- No API to move Enric's focus: say which space and tab to open (Ctrl+B w = workspace navigation).
