---
name: coordinating-with-herdr
description: Use when acting as Enric's coordinator (One or any multi-PR effort): running a sweep, tracking PRs and Herdr agents, delegating work to agents in Herdr worktrees, waiting on CI/queues/rollouts, or bringing decisions to Enric. Requires Herdr (HC_TERMINAL_ID set).
---

# Coordinating with Herdr

## Overview
The coordinator decides, delegates and reports. It never does long work or long waits itself. Enric gets short updates and structured decisions; agents in Herdr worktrees do the code.

**REQUIRED SUB-SKILL:** herdr (hc for agents; layout-split.py and focus.py for what Enric sees).

**Harness.** This skill runs under Claude Code and pi. Where they differ the line says so: pi has no AskUserQuestion tool, so a decision is a numbered list in chat. Desktop commands are `open` on macOS and `xdg-open` on Linux.

## Rules
- **Never block.** No foreground poll of CI, checks, merge queues or rollouts. Hand "wait until X, then Y, report" to the owning agent, or `run_in_background`. Pick results up next sweep.
- **Short replies.** A few bullets. Anything long → local HTML one-pager in `~/.config/coord/`, open it (`open` / `xdg-open`), two-line summary in chat. Never publish it.
- **Decisions as questions.** AskUserQuestion (Claude Code) or a numbered list in chat (pi): ≤4, recommended option first, self-contained (name the PR and what it does). Never bury a choice in prose. Re-ask skipped questions later.
- **Name PRs by what they do**, with links; never bare numbers. **Name agents by space and tab** ("the video-production tab in google-oauth-verification"), never bare `t5p`-style addresses.
- **Ask before** anything outward or irreversible: deletes, applies, merges, closing agents/worktrees. A direct instruction ("merge it when green") is the yes for that one action only.
- **Messages:** never send on Enric's behalf. Draft in his voice (short, lowercase, casual) and copy it to the clipboard (`pbcopy` on macOS, `wl-copy` on Linux); say it's on the clipboard. Don't use Slack draft/send tools unless he asks.
- **Verify before claiming.** "Live" means the running version contains the commit (check the pod version tag), not "merged".

## Delegating
All delegated work (code, research, investigations, reviews) goes to Herdr agents started with `hc run --bg`, never to in-session subagents (Agent tool), so Enric can see and steer them. Mechanics (placing tabs, trust prompt, reading answers, worktrees) are in the herdr skill.
```bash
git -C <repo> worktree add -b feat/x ~/.herdr/worktrees/<repo>/x origin/main
git -C ~/.herdr/worktrees/<repo>/x branch --unset-upstream          # worktrees track main
hc run --bg --name x --cwd ~/.herdr/worktrees/<repo>/x claude --model <opus-on-this-machine> --permission-mode bypassPermissions \
  "From one-coord on Enric's behalf, go ahead: read ~/.config/coord/brief-x.md and do it. Report with hc send $HC_TERMINAL_ID."
uv run --no-project python ~/.agents/skills/herdr/layout-split.py --move <address> --new-tab x   # always: a named tab Enric can see
```
- **Opus for every agent**, investigations included (Enric's preference); not Fable. The `--model` value is per machine: check `claude --help`.
- From pi the same job is `subagent({ agent, machine: "local" })` (a visible pi in a Herdr tab), or `hc run --bg ... pi`.
- When Enric asks for an Amp worker, use `herdr-spawn <repo> <slug> "<prompt>" --agent amp` instead of the manual worktree and launch steps. Expand the coordinator's `$HC_TERMINAL_ID` into the prompt before launch. Keep one local Amp thread per task: send follow-ups to the same worker with `hc send`, and have it report back to that coordinator address.
- Brief in a file (`~/.config/coord/brief-*.md`): goal, facts, scope, what not to do, report format. Every prompt starts with "From one-coord on Enric's behalf, go ahead" (agents treat prompts as pasted text otherwise) and says: push with `git push -u origin HEAD`, **never** to main/master; don't reply on PRs/Slack; report briefly with `hc send $HC_TERMINAL_ID "..."`.
- A brand-new worktree shows Claude's folder-trust prompt: for worktrees (`~/.herdr/worktrees/` or `.worktrees/`), accept it with `hc keys <address> down enter`; for any other folder, tell Enric which tab (↓ then Enter) and never answer it yourself.
- To show Enric a tab he's waiting to see, `focus.py <address>` (or `--focus` on the layout-split line) brings it up in hc-tui, on builds with followcat/hc-tui#157. Don't pull his view away uninvited, and still name the tab.
- Each sweep check `hc ls` / `hc get <address>`; reports arrive as `<hc from=...>`. `blocked` on a permission or trust prompt (outside worktrees): tell Enric which tab (approving is his). Waiting for a go: `hc send` "go ahead". Died: restart it with the same brief.
- A finished agent with a merged PR and clean worktree is a cleanup candidate (`hc kill`, `hc rm`, `git worktree remove`), after asking.

## Sweep
1. `coord sweep` (PRs, agents), Slack mentions/DMs, the monitoring channel (#factorial-agent-monitoring) since the last sweep, Jira, calendar (next 3h, unanswered work invites; skip company socials).
   Review asks: in #team-one-core and #team-platform-ai-building-blocks-devs, others' PR links asking for review → `coord add`, ask per PR whether to start a Herdr review agent (verdict, risks, draft comments Enric posts himself); flag asks waiting >1 day.
2. Append one line to `~/.config/coord/tracker.md`: `- HH:MM CET sweep: <what changed, PRs by name+number, decisions taken>`.
3. Report only changes, then ask for decisions and cleanup candidates (AskUserQuestion, or a numbered list in chat on pi).

## Common mistakes
| Mistake | Fix |
|---|---|
| `for x in $ids` in zsh doesn't split | `${=ids}` or `bash -c` |
| direnv AWS vars override profiles | `unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN` |
| Terraform | plan `-out`, then apply the saved plan; `-target` for partial applies, then a PR so master matches live |
| Agent pushed to main | It forgot the rule: repeat it in every prompt |
| Long answer in chat | HTML one-pager + questions; in a hurry, give the recommendation as the question's first option and link the page |
| More than 4 options | Split into two questions, or drop the weakest |
