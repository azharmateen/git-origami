"""Execute rebase: write todo file, run rebase, handle results."""

from __future__ import annotations

from dataclasses import dataclass

from .commit_list import CommitList
from .git_ops import (
    GitError,
    abort_rebase,
    create_backup_branch,
    execute_rebase,
    is_rebase_in_progress,
)
from .safety import SafetyReport, dry_run, run_safety_checks


@dataclass
class RebaseResult:
    success: bool
    message: str
    backup_branch: str | None = None
    todo_preview: str = ""


def perform_rebase(
    commit_list: CommitList,
    base_ref: str,
    dry: bool = False,
    create_backup: bool = True,
    cwd: str | None = None,
) -> RebaseResult:
    """Execute the full rebase workflow with safety checks.

    Args:
        commit_list: The configured commit list with actions.
        base_ref: The base reference for the rebase.
        dry: If True, just show what would happen.
        create_backup: If True, create a backup branch first.
        cwd: Working directory.

    Returns:
        RebaseResult with status and details.
    """
    # Validate
    errors = commit_list.validate()
    if errors:
        return RebaseResult(
            success=False,
            message="Validation failed:\n" + "\n".join(f"  - {e}" for e in errors),
            todo_preview=commit_list.to_todo(),
        )

    # Dry run
    if dry:
        preview = dry_run(commit_list)
        return RebaseResult(
            success=True,
            message="Dry run complete. No changes made.",
            todo_preview=preview,
        )

    # Safety checks
    report = run_safety_checks(commit_list, cwd=cwd)
    if not report.can_proceed:
        failed = [c for c in report.checks if not c.passed and c.severity == "error"]
        msg = "Safety checks failed:\n" + "\n".join(f"  - {c.message}" for c in failed)
        return RebaseResult(success=False, message=msg)

    # Create backup
    backup_name = None
    if create_backup:
        try:
            backup_name = create_backup_branch(cwd=cwd)
        except GitError as e:
            return RebaseResult(
                success=False,
                message=f"Failed to create backup branch: {e}",
            )

    # Execute
    try:
        success, message = execute_rebase(commit_list, base_ref, cwd=cwd)
        return RebaseResult(
            success=success,
            message=message,
            backup_branch=backup_name,
            todo_preview=commit_list.to_todo(),
        )
    except GitError as e:
        return RebaseResult(
            success=False,
            message=str(e),
            backup_branch=backup_name,
        )


def restore_from_backup(backup_branch: str, cwd: str | None = None) -> bool:
    """Restore from a backup branch by resetting to it."""
    from .git_ops import _run_git
    try:
        if is_rebase_in_progress(cwd):
            abort_rebase(cwd)
        _run_git("reset", "--hard", backup_branch, cwd=cwd)
        return True
    except GitError:
        return False
