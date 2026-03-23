"""Git operations: get commit list, execute rebase, handle conflicts."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .commit_list import Commit, CommitList, RebaseAction


class GitError(Exception):
    """Raised when a git command fails."""
    pass


def _run_git(*args: str, cwd: str | None = None) -> str:
    """Run a git command and return stdout."""
    cmd = ["git"] + list(args)
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=30,
        )
        if result.returncode != 0:
            raise GitError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
        return result.stdout.strip()
    except subprocess.TimeoutExpired:
        raise GitError(f"git {' '.join(args)} timed out")
    except FileNotFoundError:
        raise GitError("git not found. Is git installed?")


def is_git_repo(path: str | None = None) -> bool:
    """Check if current directory is a git repository."""
    try:
        _run_git("rev-parse", "--git-dir", cwd=path)
        return True
    except GitError:
        return False


def get_current_branch(cwd: str | None = None) -> str:
    """Get the current branch name."""
    return _run_git("rev-parse", "--abbrev-ref", "HEAD", cwd=cwd)


def has_uncommitted_changes(cwd: str | None = None) -> bool:
    """Check if there are uncommitted changes."""
    try:
        status = _run_git("status", "--porcelain", cwd=cwd)
        return bool(status.strip())
    except GitError:
        return False


def get_rebase_range(onto: str | None = None, last: int | None = None, cwd: str | None = None) -> str:
    """Determine the rebase range.

    Args:
        onto: Rebase onto this branch/ref.
        last: Take the last N commits.
        cwd: Working directory.

    Returns:
        The base ref for rebase (e.g., 'main' or 'HEAD~5').
    """
    if last:
        return f"HEAD~{last}"

    if onto:
        # Verify the target exists
        try:
            _run_git("rev-parse", "--verify", onto, cwd=cwd)
        except GitError:
            raise GitError(f"Branch or ref '{onto}' not found")
        return onto

    # Default: find the upstream tracking branch
    try:
        upstream = _run_git("rev-parse", "--abbrev-ref", "@{upstream}", cwd=cwd)
        return upstream
    except GitError:
        pass

    # Fallback: try main or master
    for branch in ("main", "master"):
        try:
            _run_git("rev-parse", "--verify", branch, cwd=cwd)
            return branch
        except GitError:
            continue

    raise GitError("Cannot determine rebase base. Use --onto or --last.")


def load_commits(base_ref: str, cwd: str | None = None) -> CommitList:
    """Load commits from HEAD back to base_ref."""
    fmt = "%H%n%h%n%s%n%an%n%ai"
    try:
        log = _run_git(
            "log", "--reverse", f"--format={fmt}", f"{base_ref}..HEAD",
            cwd=cwd,
        )
    except GitError as e:
        raise GitError(f"Failed to load commits: {e}")

    if not log.strip():
        return CommitList()

    lines = log.strip().split("\n")
    commits = []
    i = 0
    while i + 4 < len(lines):
        commits.append(Commit(
            sha=lines[i],
            short_sha=lines[i + 1],
            message=lines[i + 2],
            author=lines[i + 3],
            date=lines[i + 4],
        ))
        i += 5

    return CommitList(commits=commits)


def create_backup_branch(prefix: str = "backup", cwd: str | None = None) -> str:
    """Create a backup branch at current HEAD."""
    import time
    ts = int(time.time())
    current = get_current_branch(cwd=cwd)
    backup_name = f"{prefix}/{current}-{ts}"
    _run_git("branch", backup_name, cwd=cwd)
    return backup_name


def is_rebase_in_progress(cwd: str | None = None) -> bool:
    """Check if a rebase is currently in progress."""
    git_dir = _run_git("rev-parse", "--git-dir", cwd=cwd)
    rebase_dir = Path(git_dir) / "rebase-merge"
    rebase_apply = Path(git_dir) / "rebase-apply"
    return rebase_dir.exists() or rebase_apply.exists()


def abort_rebase(cwd: str | None = None) -> None:
    """Abort an in-progress rebase."""
    _run_git("rebase", "--abort", cwd=cwd)


def execute_rebase(commit_list: CommitList, base_ref: str, cwd: str | None = None) -> tuple[bool, str]:
    """Execute the rebase with the given todo list.

    Returns:
        (success, message) tuple.
    """
    # Write the todo file
    todo = commit_list.to_todo()

    # Use GIT_SEQUENCE_EDITOR to inject our todo list
    env = os.environ.copy()

    # Create a temporary script that writes the todo
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False) as f:
        f.write("#!/bin/sh\n")
        # Write the todo list to the file passed as $1
        escaped_todo = todo.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")
        f.write(f'printf "%s\\n" "{escaped_todo}" > "$1"\n')
        script_path = f.name

    os.chmod(script_path, 0o755)
    env["GIT_SEQUENCE_EDITOR"] = script_path

    try:
        result = subprocess.run(
            ["git", "rebase", "-i", base_ref],
            capture_output=True,
            text=True,
            cwd=cwd,
            env=env,
            timeout=60,
        )

        if result.returncode == 0:
            return True, "Rebase completed successfully"
        else:
            stderr = result.stderr.strip()
            if "CONFLICT" in stderr or "conflict" in stderr.lower():
                return False, f"Rebase paused due to conflicts. Resolve them and run 'git rebase --continue'.\n{stderr}"
            return False, f"Rebase failed: {stderr}"
    except subprocess.TimeoutExpired:
        return False, "Rebase timed out"
    finally:
        os.unlink(script_path)
