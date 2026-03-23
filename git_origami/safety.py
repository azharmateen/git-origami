"""Safety: backup branches, dry-run mode, conflict detection."""

from __future__ import annotations

from dataclasses import dataclass, field

from .commit_list import CommitList, RebaseAction
from .git_ops import (
    GitError,
    create_backup_branch,
    get_current_branch,
    has_uncommitted_changes,
    is_git_repo,
    is_rebase_in_progress,
)


@dataclass
class SafetyCheck:
    passed: bool
    message: str
    severity: str = "error"  # "error", "warning", "info"


@dataclass
class SafetyReport:
    checks: list[SafetyCheck] = field(default_factory=list)

    @property
    def can_proceed(self) -> bool:
        return all(c.passed for c in self.checks if c.severity == "error")

    @property
    def warnings(self) -> list[SafetyCheck]:
        return [c for c in self.checks if not c.passed and c.severity == "warning"]


def run_safety_checks(commit_list: CommitList, cwd: str | None = None) -> SafetyReport:
    """Run all safety checks before rebase."""
    report = SafetyReport()

    # Check: is a git repo
    if not is_git_repo(cwd):
        report.checks.append(SafetyCheck(
            passed=False,
            message="Not a git repository",
            severity="error",
        ))
        return report

    report.checks.append(SafetyCheck(passed=True, message="Git repository detected"))

    # Check: no uncommitted changes
    if has_uncommitted_changes(cwd):
        report.checks.append(SafetyCheck(
            passed=False,
            message="Uncommitted changes detected. Commit or stash them first.",
            severity="error",
        ))
    else:
        report.checks.append(SafetyCheck(passed=True, message="Working tree is clean"))

    # Check: no rebase in progress
    if is_rebase_in_progress(cwd):
        report.checks.append(SafetyCheck(
            passed=False,
            message="A rebase is already in progress. Finish or abort it first.",
            severity="error",
        ))
    else:
        report.checks.append(SafetyCheck(passed=True, message="No rebase in progress"))

    # Check: not on detached HEAD
    try:
        branch = get_current_branch(cwd)
        if branch == "HEAD":
            report.checks.append(SafetyCheck(
                passed=False,
                message="Detached HEAD state. Check out a branch first.",
                severity="error",
            ))
        else:
            report.checks.append(SafetyCheck(
                passed=True, message=f"On branch: {branch}",
            ))
    except GitError:
        report.checks.append(SafetyCheck(
            passed=False,
            message="Cannot determine current branch",
            severity="error",
        ))

    # Check: commit list validation
    errors = commit_list.validate()
    if errors:
        for err in errors:
            report.checks.append(SafetyCheck(
                passed=False,
                message=err,
                severity="error",
            ))
    else:
        report.checks.append(SafetyCheck(
            passed=True,
            message=f"Commit list valid ({len(commit_list)} commits)",
        ))

    # Warning: dropping lots of commits
    dropped = sum(1 for c in commit_list.commits if c.action == RebaseAction.DROP)
    if dropped > 0:
        pct = (dropped / len(commit_list)) * 100 if len(commit_list) > 0 else 0
        if pct > 50:
            report.checks.append(SafetyCheck(
                passed=False,
                message=f"Dropping {dropped}/{len(commit_list)} commits ({pct:.0f}%)",
                severity="warning",
            ))

    # Warning: rewriting many commits
    if len(commit_list) > 20:
        report.checks.append(SafetyCheck(
            passed=False,
            message=f"Rewriting {len(commit_list)} commits. This may take a while.",
            severity="warning",
        ))

    return report


def dry_run(commit_list: CommitList) -> str:
    """Generate a dry-run preview of what the rebase would do."""
    lines = []
    lines.append("=== Dry Run Preview ===")
    lines.append("")

    summary = commit_list.summary()
    for action, count in sorted(summary.items()):
        lines.append(f"  {action}: {count}")
    lines.append("")

    lines.append("Todo list:")
    lines.append(commit_list.to_todo())
    lines.append("")
    lines.append("No changes were made (dry run).")

    return "\n".join(lines)
