"""Commit list model: load commits, track actions, reorder, validate."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RebaseAction(str, Enum):
    PICK = "pick"
    REWORD = "reword"
    EDIT = "edit"
    SQUASH = "squash"
    FIXUP = "fixup"
    DROP = "drop"

    @property
    def short(self) -> str:
        return {
            "pick": "p",
            "reword": "r",
            "edit": "e",
            "squash": "s",
            "fixup": "f",
            "drop": "d",
        }[self.value]

    @property
    def color(self) -> str:
        return {
            "pick": "green",
            "reword": "yellow",
            "edit": "cyan",
            "squash": "magenta",
            "fixup": "blue",
            "drop": "red",
        }[self.value]


@dataclass
class Commit:
    sha: str
    short_sha: str
    message: str
    author: str
    date: str
    action: RebaseAction = RebaseAction.PICK

    def to_todo_line(self) -> str:
        return f"{self.action.value} {self.short_sha} {self.message}"


@dataclass
class CommitList:
    commits: list[Commit] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.commits)

    def __getitem__(self, idx: int) -> Commit:
        return self.commits[idx]

    @property
    def has_changes(self) -> bool:
        """Check if any commit action is not pick, or order changed."""
        return any(c.action != RebaseAction.PICK for c in self.commits)

    def move_up(self, idx: int) -> bool:
        """Move a commit up (earlier in the list). Returns True if moved."""
        if idx <= 0 or idx >= len(self.commits):
            return False
        self.commits[idx], self.commits[idx - 1] = self.commits[idx - 1], self.commits[idx]
        return True

    def move_down(self, idx: int) -> bool:
        """Move a commit down (later in the list). Returns True if moved."""
        if idx < 0 or idx >= len(self.commits) - 1:
            return False
        self.commits[idx], self.commits[idx + 1] = self.commits[idx + 1], self.commits[idx]
        return True

    def set_action(self, idx: int, action: RebaseAction) -> None:
        """Set the rebase action for a commit."""
        if 0 <= idx < len(self.commits):
            self.commits[idx].action = action

    def cycle_action(self, idx: int) -> None:
        """Cycle through actions: pick -> reword -> edit -> squash -> fixup -> drop -> pick."""
        if 0 <= idx < len(self.commits):
            actions = list(RebaseAction)
            current = actions.index(self.commits[idx].action)
            self.commits[idx].action = actions[(current + 1) % len(actions)]

    def validate(self) -> list[str]:
        """Validate the commit list. Returns list of error messages."""
        errors = []

        if not self.commits:
            errors.append("No commits to rebase")
            return errors

        # First commit can't be squash or fixup
        if self.commits[0].action in (RebaseAction.SQUASH, RebaseAction.FIXUP):
            errors.append(
                f"First commit cannot be {self.commits[0].action.value}. "
                "There's nothing to squash into."
            )

        # Check for squash/fixup after drop
        for i in range(1, len(self.commits)):
            if self.commits[i].action in (RebaseAction.SQUASH, RebaseAction.FIXUP):
                # Find previous non-dropped commit
                prev_active = None
                for j in range(i - 1, -1, -1):
                    if self.commits[j].action != RebaseAction.DROP:
                        prev_active = self.commits[j]
                        break
                if prev_active is None:
                    errors.append(
                        f"Commit {self.commits[i].short_sha}: "
                        f"cannot {self.commits[i].action.value} - all previous commits are dropped"
                    )

        # All dropped = nothing to rebase
        if all(c.action == RebaseAction.DROP for c in self.commits):
            errors.append("All commits are dropped. Nothing to rebase.")

        return errors

    def to_todo(self) -> str:
        """Generate git-rebase-todo content."""
        lines = []
        for commit in self.commits:
            lines.append(commit.to_todo_line())
        return "\n".join(lines)

    def summary(self) -> dict[str, int]:
        """Count commits by action."""
        counts: dict[str, int] = {}
        for c in self.commits:
            key = c.action.value
            counts[key] = counts.get(key, 0) + 1
        return counts
