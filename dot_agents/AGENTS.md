# Global Agent Instructions

## Python
Anything that runs Python must use `uv`. Create environments with `uv venv`, install with `uv pip install` (or `uv add` in a uv project), and run scripts with `uv run`. Do not use `python -m venv`, `virtualenv`, `source .venv/bin/activate`, bare `python`/`pip`, `pip install --user`, or conda.

## Delegation
Before starting a multi-step task, check whether any part is self-contained (needs no conversation history) and mechanical enough to hand to a cheaper agent with a small fresh context (bulk edits, path fixes, downloads of a known list, checklists). If so, use the delegating-simple-tasks skill and follow its threshold; if not, just do the work.

## Showing images (Collie)
I often follow sessions from my phone through Collie (ColliePWA), so I can't see the desktop screen or side panes. To show me a picture, save it to a local file and open it with the Read tool: Collie's Chat view draws images returned by tool results inside the tool card. Markdown image links in replies don't render there, and terminal renders in a Herdr pane are no use.

How I'm connected decides how to show an image:
- **Collie (phone app):** Read the image file; Collie draws tool-result images.
- **Terminal over Herdr (also when I'm away):** Read images don't show there. Draw the image inline with kitty graphics escapes written to Claude's own pts (keep it small, ~900 px JPEG/PNG, `c=60`, save/restore the cursor). Never open a separate pane or the desktop viewer.
- If you don't know which one, do both: kitty to the pts, then Read.

## Personal instructions

- Never add a "🤖 Generated with Claude Code" (or similar) line to pull request titles or descriptions.

## Pull request descriptions

Write PR descriptions a reviewer can read in a minute: plain words, short, to the point, in sections.

- `## Why`: the problem in one or two sentences, with numbers when there are any.
- `## What changes`: one bullet per change, in the reviewer's terms, not how the code works.
- `## How it's checked`: what ran, and what enforces it (tests, required CI checks).
- `## Notes`: only decisions or open points the reviewer should weigh. Leave it out when there are none.

No other headings, no filler, no attribution lines. This format overrides a repository's own PR description format.

## Replies and decisions

- Keep replies short by default: a few lines or bullets. No long paragraphs unless asked.
- If an answer needs to be long (a report, plan, comparison or explainer), write a local one-page HTML file and open it, with a two-line summary in chat. Local only, never published.
- Distill every choice the user has to make into a structured question (AskUserQuestion, or the harness equivalent): at most 4, recommended option first, each self-contained. Do not bury decisions in prose.
- Refer to agents and terminals by their workspace or tab name (e.g. "the CASA lead in google-oauth-verification"), never by bare hc addresses like t5p; addresses mean nothing to me.
