# Personal Herdr Setup (`AGENTS.local.md`)

- **Chezmoi owns all config/mods/layouts/scripts:** Edit files in `/home/enric/code/dotfiles/private_dot_config/herdr-app/` (and `dot_local/bin/`, `dot_agents/skills/`) and apply with `chezmoi apply`. Never commit runtime state (`view.json`, `shared.json`, `layouts/.state/`, `AGENTS.md`, `*.d.ts`, `frame/`).
- **Layout:** `layouts/focused.json` (cloned from `main`), using `mods/minimal-side` for the sidebar (active space + attention/working spaces & agents only, with a `+N quiet` trigger to `picker`).
- **Custom Mods:**
  - `mods/minimal-side`: Filtered sidebar preserving `sheet-tabs` rail/panel compatibility.
  - `mods/triage`: Full-screen cross-machine Agent Triage Dashboard (`ctrl-shift-a`), keeps overlay open during batch triage (`reply`, `approve`, `pin`, `settle`, `park`, `kill`), closes on `Enter` (jump) or `Esc`.
  - `mods/resize-mode`: Keyboard split resize (`ctrl-shift-r` -> `h/j/k/l`, `z` zoom, `Esc`/`Enter` exit).
  - `mods/copy-mode`: Keyboard terminal selection & copy (`ctrl-shift-space` -> `hjkl`/`0`/`$`/`^u`/`^d`/`g`/`G`/`V`/`y`).
  - `mods/pin-toggle`: Toggles `terminal.pin` on the focused terminal (`alt-p`).
- **Look:** `themes/tokyo-night.json` + `JetBrainsMono Nerd Font` (`font_size: 12`, `pane_gaps: "4"`).
- **CLI helpers:** `herdr-find`, `herdr-spawn`, `herdr-upgrade` in `~/.local/bin/` target `hc` + `herdr-app` (not the legacy `herdr` TUI).
