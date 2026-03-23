"""Click CLI for git-origami: visual interactive git rebase."""

from __future__ import annotations

import sys

import click
from rich.console import Console

from . import __version__
from .commit_list import CommitList
from .executor import perform_rebase
from .git_ops import (
    GitError,
    get_current_branch,
    get_rebase_range,
    has_uncommitted_changes,
    is_git_repo,
    is_rebase_in_progress,
    load_commits,
)
from .safety import dry_run

console = Console()


@click.command()
@click.option("--onto", default=None, help="Rebase onto this branch or ref")
@click.option("--last", default=None, type=int, help="Rebase the last N commits")
@click.option("--dry-run", "dry", is_flag=True, help="Preview rebase plan without executing")
@click.option("--no-backup", is_flag=True, help="Skip creating a backup branch")
@click.option("--no-tui", is_flag=True, help="Non-interactive mode (print commit list and exit)")
@click.version_option(version=__version__)
def cli(onto: str | None, last: int | None, dry: bool, no_backup: bool, no_tui: bool):
    """git-origami: Visual TUI for interactive git rebase.

    Navigate commits with arrow keys, change actions with keyboard shortcuts,
    reorder with Shift+arrows, and execute the rebase with Enter.

    \b
    Keyboard shortcuts in TUI:
      p = pick, r = reword, e = edit
      s = squash, f = fixup, d = drop
      Space = cycle through actions
      Shift+Up/Down = reorder commits
      Enter = execute rebase
      q/Escape = quit without rebasing
    """
    if not is_git_repo():
        console.print("[red]Error: Not a git repository[/red]")
        sys.exit(1)

    if has_uncommitted_changes():
        console.print("[red]Error: Uncommitted changes. Commit or stash them first.[/red]")
        sys.exit(1)

    if is_rebase_in_progress():
        console.print("[red]Error: A rebase is already in progress.[/red]")
        console.print("Run [cyan]git rebase --continue[/cyan] or [cyan]git rebase --abort[/cyan]")
        sys.exit(1)

    # Determine rebase range
    try:
        base_ref = get_rebase_range(onto=onto, last=last)
    except GitError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)

    # Load commits
    try:
        commit_list = load_commits(base_ref)
    except GitError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)

    if not commit_list.commits:
        console.print("[yellow]No commits to rebase.[/yellow]")
        sys.exit(0)

    branch = get_current_branch()
    console.print(f"[bold]git-origami[/bold] rebase on [cyan]{branch}[/cyan] ({len(commit_list)} commits, base: {base_ref})")

    # Non-interactive mode
    if no_tui or dry:
        if dry:
            console.print(dry_run(commit_list))
        else:
            for c in commit_list.commits:
                console.print(f"  [green]pick[/green] {c.short_sha} {c.message}")
        sys.exit(0)

    # Launch TUI
    try:
        from .app import OrigamiApp
        app = OrigamiApp(commit_list, base_ref, dry_run=dry)
        result = app.run()
    except ImportError:
        console.print("[red]Error: textual not installed.[/red]")
        console.print("Install with: [cyan]pip install textual[/cyan]")
        sys.exit(1)

    if result is None:
        console.print("[yellow]Rebase cancelled.[/yellow]")
        sys.exit(0)

    # Execute rebase
    console.print("\n[bold]Executing rebase...[/bold]")
    rebase_result = perform_rebase(
        commit_list=result,
        base_ref=base_ref,
        create_backup=not no_backup,
    )

    if rebase_result.backup_branch:
        console.print(f"[dim]Backup branch: {rebase_result.backup_branch}[/dim]")

    if rebase_result.success:
        console.print(f"[green]{rebase_result.message}[/green]")
    else:
        console.print(f"[red]{rebase_result.message}[/red]")
        sys.exit(1)


def main():
    cli()


if __name__ == "__main__":
    main()
