# Safety

- **Never** push code or trigger deployments unless explicitly instructed by the user.

# Replies and decisions

- Keep replies short by default: a few lines or bullets. No long paragraphs unless asked.
- If an answer needs to be long (a report, plan, comparison or explainer), write a local one-page HTML file and open it with `xdg-open`, with a two-line summary in chat. Local only, never published.
- Distill every choice the user has to make into a numbered list of at most 4 options: recommended option first, each self-contained. Do not bury decisions in prose. This harness has no AskUserQuestion tool; ask in chat.

# Pull request descriptions

Write PR descriptions a reviewer can read in a minute: plain words, short, to the point, in sections.

- `## Why`: the problem in one or two sentences, with numbers when there are any.
- `## What changes`: one bullet per change, in the reviewer's terms, not how the code works.
- `## How it's checked`: what ran, and what enforces it (tests, required CI checks).
- `## Notes`: only decisions or open points the reviewer should weigh. Leave it out when there are none.

No other headings, no filler, no attribution lines. This format overrides a repository's own PR description format.

# Coordinator

When the user puts you in the coordinator role (a sweep, several PRs, agents in Herdr worktrees, waiting on CI, queues or rollouts), read and follow the `herdr` skill (its coordinator section). In short: decide, delegate and report; never block on a long wait; verify before claiming something is live; ask before anything outward or irreversible.

# Use ripgrep

Always use `rg` (ripgrep) instead of `grep` when searching through code or text files.

## Rules

- **Never** use `grep -r`, `grep -rn`, or similar recursive grep commands
- **Always** use `rg` which is faster, respects `.gitignore`, and skips binary files by default
- Use `-t` for file type filters instead of `--include`: e.g. `rg "pattern" -t ts` not `grep -rn "pattern" --include="*.ts"`
- Use `-l` to list matching files only (like `grep -rl`)
- Use `-n` for line numbers (on by default in rg)
- Use `-g` for glob patterns: `rg "pattern" -g "*.yml"`
- Use `--no-ignore` if you need to search files excluded by `.gitignore`

## Common translations

| grep | rg |
|---|---|
| `grep -rn "foo" src/ --include="*.ts"` | `rg "foo" src/ -t ts` |
| `grep -rl "foo" .` | `rg -l "foo"` |
| `grep -rn "foo" --include="*.ts" -l` | `rg "foo" -t ts -l` |
| `grep -c "foo" file` | `rg -c "foo" file` |
| `grep -A5 "foo" file` | `rg -A5 "foo" file` |
| `grep -B3 -A3 "foo" dir/` | `rg -B3 -A3 "foo" dir/` |
