---
name: multica
description: Use when the user mentions Multica, the Multica daemon or board, filing or assigning issues to agents on a board, autopilots (scheduled or webhook-triggered agent runs), Multica runtimes, squads, or reading a Multica run's transcript; or when a task involves multica.internal.factorial.dev or the `multica` CLI.
---

# Multica

Multica is a task board and dispatcher for coding agents. Issues live on a board (Backlog, Todo, In Progress, In Review, Done); assigning an issue to an **agent** (or a **squad** of agents) starts a **run** on that agent's **runtime**. A runtime is an agent CLI (claude, codex, pi, amp, antigravity...) found on PATH by a local **daemon** that polls the server. **Autopilots** start runs on a cron or webhook. Agents comment on the issue as they go and open PRs.

- Factorial self-hosts it at https://multica.internal.factorial.dev (login with Factorial ID).
- Runs are headless: Claude is spawned as `claude -p --permission-mode bypassPermissions --disallowedTools AskUserQuestion`. No permission prompts, no questions, no terminal to take over. Each run works in `~/multica_workspaces/multica-task-*` with repos as git worktrees.
- CLI: `multica` (Homebrew, on the Mac only, not on central). `multica <cmd> --help` is complete and accurate; check it before guessing a flag.

## Rules

- **Shared changes need Enric's OK.** Creating, assigning, commenting, changing status, triggering an autopilot, adding repos/skills/MCP, editing agents: all are visible to the team and can start agent runs that push code. Ask first, with the exact command. Reading is fine.
- **Never put tokens in commands or files.** The CLI is already logged in (`~/.multica/config.json`). Don't print the token (`auth status` shows a prefix only), don't pass `--show-secrets`, and give secrets to `--custom-env-stdin` / `--mcp-config-stdin`, never on the command line.
- `assign`, and `status todo`, start a run unless you pass `--no-start`.
- Write multi-line text with `--description-file` / `--content-file` (path inside cwd) or `--description-stdin` / `--content-stdin`, not a long quoted string.

## Workspaces

```bash
multica workspace list            # * marks the default (Enric's: "Enric's workspace"; team: "One", slug one)
multica --workspace-id <full-uuid> issue list     # one-off; needs the FULL uuid (--full-id), not the short prefix
multica workspace switch one      # changes the default for every later command: ask first
```

## Daemon

The daemon runs in the Herdr terminal named **multica-daemon** (`multica daemon start --foreground`), so Enric can see it in hc-tui. Never start it with plain `multica daemon start` (that backgrounds it, hidden) or enable `daemon autostart`.

```bash
multica daemon status             # running?, pid, uptime, detected agents, skipped agents and why
multica daemon logs -n 100        # ~/.multica/daemon.log; -f to follow (use hc run --bg for that, not a blocking call)
multica runtime list              # runtimes per machine, online/offline
hc ls | jq '.terminals[]|select(.name=="multica-daemon")'
```

Restart: `hc interrupt <daemon terminal>` then `hc send <daemon terminal> "multica daemon start --foreground"`. If no such terminal exists, start it with the herdr skill (`hc run --bg --name multica-daemon ...`) in the multica-daemon space, and tell Enric.

## Reading

All list commands default to a table; add `--output json` for scripting (most `get`/`create` default to json). `--full-id` shows full UUIDs in tables. Issues take a key (`ONE-12`) or UUID.

```bash
multica issue list --status in_progress --assignee Mika --limit 20
multica issue list --output json --fields identifier,title,status,assignee_id
multica issue search "oauth"
multica issue get ONE-12
multica issue timeline ONE-12                    # status/assignee history, time stuck
multica issue comment list ONE-12 --roots-only --summary     # scan, then:
multica issue comment list ONE-12 --thread <comment-id> --tail 5 --output json --compact
multica issue pull-requests ONE-12
multica issue children ONE-12                    # sub-issues by stage
multica issue usage ONE-12                       # tokens

multica agent list                               # name, status, runtime
multica agent get <agent-uuid>                   # instructions, model, runtime_id, permission_mode
multica agent tasks <agent-uuid> --limit 20      # its runs
multica squad list; multica project list; multica repo list; multica label list
multica inbox list --unread                      # Enric's notifications (don't mark read without asking)
multica runtime usage <runtime-uuid> --days 7
```

`agent get/tasks` need the full UUID (`agent list --output json | jq -r '.[]|"\(.id) \(.name)"'`).

## Runs and transcripts

```bash
multica issue runs ONE-12                        # all runs, newest first
multica issue runs ONE-12 --active --output json # in flight; can_supplement says if it can be steered
multica issue run-messages <run-id> --issue ONE-12 --output json            # full transcript: text, tool calls, results
multica issue run-messages <run-id> --issue ONE-12 --since <seq>            # only new messages: poll this to follow a run
```

To follow a run, poll `run-messages --since <last seq>` every minute or so, or `issue runs --active` until it's gone, then read the final comments. Don't block a turn on a long loop; use `hc run --bg` or `hc wait` patterns from the herdr skill.

Acting on a run (ask first): `issue comment add ONE-12 --content-file msg.md --steer <run-id>` (add a message to the running turn), `issue cancel-task <run-id> --issue ONE-12`, `issue rerun-task <run-id> [--fresh]`.

## Creating and assigning (ask first)

```bash
multica issue create --title "..." --description-file brief.md \
  --project <project-uuid> --assignee "<agent or squad name>" \
  --status todo --priority high --due-date 2026-12-20 \
  [--parent ONE-3 --stage 1] [--blocked-by ONE-4] [--attachment ./shot.png]
multica issue label add ONE-12 <label-uuid>      # labels are added after create (label list --full-id)
multica issue assign ONE-12 --to "<agent>"       # starts a run; --no-start to only set the owner
multica issue status ONE-12 in_review            # keys: backlog todo in_progress in_review done blocked cancelled
```

- **Repo**: there is no `--repo` on issues. The agent gets the repos from the issue's **project** (`project resource list <project>`) or the workspace registry (`repo list`). Pick the project that has the repo, or ask Enric to add one.
- **Assignee**: a member, agent or squad name (fuzzy) or `--assignee-id`. The agent's runtime decides which machine and CLI runs it.
- The brief is the issue description: the agent sees only that, comments and its project/repo. Write it like a Herdr brief (goal, context, done-when, what not to touch).
- `create` refuses an active duplicate unless `--allow-duplicate`.

## Autopilots

An autopilot runs an agent or squad on a schedule or webhook. Mode `create_issue` files a new issue each time (title from `--issue-title-template`, `{{date}}` only); `run_only` just runs. `--description` is the run prompt. Auto-pauses at ~90% failure.

```bash
multica autopilot list [--status active]
multica autopilot get <id>                       # webhook secrets redacted; never --show-secrets
multica autopilot runs <id> --limit 10
multica autopilot trigger-list <id>
# ask first:
multica autopilot create --title "..." --agent "<agent>" --mode create_issue --description "..." [--project <id>]
multica autopilot trigger-add <id> --kind schedule --cron "0 7 * * 1-5" --timezone Europe/Madrid   # or --kind webhook
multica autopilot trigger <id>                   # run once now
```

## Agents, skills and MCP

A Multica agent = runtime + model + instructions + skills + MCP servers + env. Skills and MCP are bound per agent and written into the run's `.claude/skills/` (or equivalent) before each run; they are NOT the skills in `~/.agents/skills`.

```bash
multica skill list; multica skill get <id>
multica agent skills list <agent-uuid>
multica agent mcp list <agent-uuid>; multica workspace mcp list   # names only, configs are write-only
# ask first:
multica skill import --url https://github.com/<org>/<repo>/tree/main/<skill>    # or --file x.zip
multica agent skills add <agent-uuid> --skill-ids <id>,<id>; multica agent mcp add <agent-uuid> <server-id>
multica agent create --name ... --runtime-id <runtime-uuid> --model claude-opus-5-5 --instructions ... --visibility private
```

## JSON for scripting

```bash
multica issue list --output json | jq '.issues[] | {identifier,title,status}'   # {issues,total,has_more,limit,offset}
multica issue runs ONE-12 --active --output json | jq '.[]? | {id,status,agent_id,can_supplement}'   # null when none
multica runtime list --output json | jq -r '.[] | "\(.name)\t\(.status)"'
```

Paginate `issue list` with `--limit`/`--offset` while `has_more` is true. Add `--debug` to see full errors.
