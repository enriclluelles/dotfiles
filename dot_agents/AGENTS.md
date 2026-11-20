# Global Agent Instructions

## Python
Anything that runs Python must use `uv`. Create environments with `uv venv`, install with `uv pip install` (or `uv add` in a uv project), and run scripts with `uv run`. Do not use `python -m venv`, `virtualenv`, `source .venv/bin/activate`, bare `python`/`pip`, `pip install --user`, or conda.

## Delegation
Before starting a multi-step task, check whether any part is self-contained (needs no conversation history) and mechanical enough to hand to a cheaper agent with a small fresh context (bulk edits, path fixes, downloads of a known list, checklists). If so, use the delegating-simple-tasks skill and follow its threshold; if not, just do the work.

## Showing images (Collie)
I often follow sessions from my phone through Collie (ColliePWA), so I can't see the desktop screen or side panes. To show me a picture, save it to a local file and open it with the Read tool: Collie's Chat view draws images returned by tool results inside the tool card. Markdown image links in replies don't render there, and terminal renders in a Herdr pane are no use.
