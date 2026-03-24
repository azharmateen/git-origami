# git-origami

[![Built with Claude Code](https://img.shields.io/badge/Built%20with-Claude%20Code-blue?logo=anthropic&logoColor=white)](https://claude.ai/code)


Visual TUI for interactive git rebase -- drag, squash, reorder commits without touching Vim.

## Features

- **Visual commit list** with color-coded rebase actions
- **Keyboard shortcuts** for pick, reword, edit, squash, fixup, drop
- **Drag-reorder** commits with Shift+Arrow keys
- **Safety first**: auto-backup branch, validation, dry-run mode
- **Conflict handling**: pauses gracefully with clear instructions
- **No Vim required**: the entire rebase workflow in a modern TUI

## Install

```bash
pip install -e .
```

## Usage

```bash
# Interactive rebase (auto-detects base branch)
git-origami

# Rebase onto a specific branch
git-origami --onto main

# Rebase the last N commits
git-origami --last 10

# Dry run (preview what would happen)
git-origami --dry-run

# Skip backup branch creation
git-origami --no-backup

# Non-interactive mode (just list commits)
git-origami --no-tui
```

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `Up` / `k` | Move cursor up |
| `Down` / `j` | Move cursor down |
| `Shift+Up` / `K` | Reorder commit up |
| `Shift+Down` / `J` | Reorder commit down |
| `Space` | Cycle through actions |
| `p` | Set action: pick |
| `r` | Set action: reword |
| `e` | Set action: edit |
| `s` | Set action: squash |
| `f` | Set action: fixup |
| `d` | Set action: drop |
| `Enter` | Execute rebase |
| `q` / `Escape` | Quit without rebasing |

## Safety Features

- **Automatic backup branch** created before every rebase
- **Validation** prevents invalid combinations (e.g., squash as first commit)
- **Dry-run mode** shows the rebase plan without executing
- **Clean working tree check** before starting
- **Conflict detection** with clear recovery instructions

## License

MIT
