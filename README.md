# Dotfiles

A dotfiles repository managed with [chezmoi](https://chezmoi.io/) to automate setup of a macOS development environment.

## Overview

This repository contains configuration files (dotfiles) for various tools and applications, managed with chezmoi. The shell is [zsh](https://www.zsh.org/) with `ZDOTDIR` pointing at `~/.config/zsh`, and it uses [Starship](https://starship.rs/) for a minimal, blazing-fast, and infinitely customizable prompt. It includes configurations for:

- zsh environment and customizations
- Starship cross-shell prompt
- Development tools
- Neovim with LazyVim
- Application configurations
- And more

Note: zsh is the only shell this repo configures. A `run_once` script installs zsh and makes it the login shell on every machine this repo is applied to; Starship is installed via Brew Bundle on macOS.

## Prerequisites

Before you begin, ensure you have the following installed on your macOS system:

- [Homebrew](https://brew.sh/) - The package manager for macOS
- [chezmoi](https://chezmoi.io/) - The dotfiles manager

## Installation

### 1. Install Homebrew

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### 2. Clone this repository

```bash
# Clone the repository
git clone https://github.com/YOURUSERNAME/dotfiles.git ~/code/dotfiles

# Navigate to the repository
cd ~/code/dotfiles
```

### 3. Install Dependencies with Brew Bundle

```bash
# Install all dependencies (apps, tools, including chezmoi)
brew bundle --file=private_dot_config/brewfile/Brewfile
```

### 4. Initialize and Apply with Chezmoi

```bash
# Initialize chezmoi with the current repository
chezmoi init ~/code/dotfiles

# Preview what changes chezmoi would make to your system
chezmoi diff

# Apply the changes if you're happy with them
chezmoi apply -v
```

## Brew Bundle

This repository includes a Brewfile which manages all the applications and tools needed. To install all dependencies:

```bash
# Navigate to the Brewfile location
cd ~/.config/brewfile

# Install all dependencies (apps, tools, etc.)
brew bundle
```

The Brewfile includes:
- CLI tools (git, asdf, fzf, neovim, etc.) - installed in `/opt/homebrew/bin/`
- Applications (casks like Alacritty, Brave, VSCode, etc.) - installed in `/Applications/`
- Development dependencies

Note: Casks (GUI applications) are installed in your system's `/Applications` directory, while CLI tools are installed in Homebrew's directory.

## Neovim Configuration

This repository includes a custom Neovim setup powered by [LazyVim](https://www.lazyvim.org/), a modern Neovim configuration framework. The configuration is automatically managed by chezmoi and will be installed in `~/.config/nvim`.

### Features

- Modern IDE-like features
- Lazy-loaded plugins for fast startup
- Built-in LSP configuration
- Telescope for fuzzy finding
- Which-key for keybinding discovery
- And many more features from LazyVim's starter template

### Usage

Once the dotfiles are installed, you can start Neovim with:

```bash
nvim
```

On first launch, LazyVim will automatically:
1. Install all configured plugins
2. Set up LSP servers for your programming languages
3. Configure treesitter for syntax highlighting

### Common Commands

- `<Space>` - Leader key, shows available commands
- `<Space>ff` - Find files
- `<Space>fg` - Live grep
- `<Space>e` - File explorer
- `<Space>gg` - Lazygit
- `<Space>l` - Lazy plugin manager

### coord (coordinator state)

`~/.local/bin/coord` (source: `dot_local/bin/executable_coord`, Python 3 stdlib, calls `gh` and `hc` (herdr-core)) collects PR and Herdr agent state so the coordinating agent only reasons about what changed.

```bash
coord add pr factorialco/factorial 130027 --note "routines"   # also: add agent <name>, add item <title> --owner X --next Y
coord ls                       # tracked items + last known state (items in ~/.config/coord/items.yaml)
coord snapshot                 # ~/.local/state/coord/latest.json (previous.json keeps the one before)
coord diff --since 2h          # changes since the oldest snapshot at/after a time (30m, 2h, ISO; 24h kept)
coord sweep                    # snapshot + changes since the last sweep, then move the sweep marker
coord diff [--json]            # only changes: merged, CI red/green, reviews, queue drops, comments, digger apply/plan, agents finished/blocked/error
coord watch                    # snapshot + diff + macOS notification for: plain `digger apply`, CI red, dropped from queue, agent blocked or in error
coord watch --install          # run watch every 5 min via LaunchAgent (off by default); --uninstall, --status
```

The LaunchAgent plist is placed by chezmoi at `~/.config/coord/local.coord.watch.plist`; `--install` copies it to `~/Library/LaunchAgents` and loads it. Log: `~/.local/state/coord/watch.log`.

## Customizing Neovim

The Neovim configuration can be customized by editing files in `~/.config/nvim/lua/`:

```bash
# Edit Neovim config with chezmoi
chezmoi edit ~/.config/nvim/lua/config/lazy.lua  # Plugin configuration
chezmoi edit ~/.config/nvim/lua/config/keymaps.lua  # Custom keymaps
chezmoi edit ~/.config/nvim/lua/config/options.lua  # Neovim options
```

After making changes:
1. Apply them with `chezmoi apply`
2. Restart Neovim for changes to take effect

## Key Components

- **Shell Configuration**: zsh configuration (`~/.config/zsh`) with aliases and fzf/direnv/mise integration
- **Prompt**: Starship cross-shell prompt with custom configuration
- **Tool Versions**: Managed with `.tool-versions` for asdf
- **Brewfile**: All applications and tools managed with Homebrew
- **Application Configs**: In the `.config` directory
- **Neovim Setup**: LazyVim-based configuration with custom plugins and settings

## Daily Usage

### Adding New Files to Your Dotfiles

When you want to add new configuration files to your dotfiles:

```bash
# Add a single file
chezmoi add ~/.config/some-config

# Add multiple files
chezmoi add ~/.config/zsh/*

# Add and edit a file immediately
chezmoi add --template ~/.ssh/config

# Add a private file (will be encrypted)
chezmoi add --encrypt ~/.ssh/id_rsa

# Add a directory and its contents recursively
chezmoi add ~/.config/zsh
```

Note: When adding files, chezmoi will automatically:
- Convert the file path to its managed equivalent (e.g., `.config/zsh` becomes `dot_config/zsh`)
- Preserve the file's permissions and attributes
- Handle templates and private files appropriately when specified

### Updating Your Dotfiles

When you make changes to your configuration:

```bash
# Edit a file managed by chezmoi
chezmoi edit ~/.zshrc

# See what changes you made
chezmoi diff

# Apply the changes
chezmoi apply

# Commit and push the changes to your repository
chezmoi cd
git add .
git commit -m "Update configuration"
git push
```

### Updating on Another Machine

```bash
# Pull the latest changes
chezmoi update
```

### Managing Homebrew Dependencies

To update your Brewfile after installing new software:

```bash
# Dump all currently installed Homebrew packages to Brewfile
brew bundle dump --force --file=~/.config/brewfile/Brewfile

# Apply changes from your Brewfile
brew bundle --file=~/.config/brewfile/Brewfile
```

## Customizing

To customize this setup for your own use:

1. Fork this repository
2. Update the `.chezmoi.toml.tmpl` file with your preferences
3. Modify the dotfiles to match your needs
4. Update the Brewfile to include your preferred applications 