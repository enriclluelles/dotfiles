# Local Homebrew tap (enric/local)

Casks Homebrew doesn't ship. A chezmoi script links this folder in as the `enric/local` tap, so the Brewfile can name its casks.

- `macdown-3000-rc`: MacDown 3000's release candidate, which has the Mermaid fixes 3000.0.8 lacks. When 3000.0.9 is final, switch the Brewfile back to `cask "macdown-3000"` and delete this cask.
