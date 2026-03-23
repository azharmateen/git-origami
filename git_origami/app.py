"""Textual TUI: interactive commit list with keyboard-driven rebase actions."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Vertical
from textual.reactive import reactive
from textual.widgets import Footer, Header, Static, Label

from .commit_list import Commit, CommitList, RebaseAction


class CommitRow(Static):
    """A single commit row in the list."""

    COMPONENT_CLASSES = {"commit--selected", "commit--action"}

    def __init__(self, commit: Commit, index: int, selected: bool = False) -> None:
        super().__init__()
        self.commit = commit
        self.index = index
        self.selected = selected

    def render(self) -> str:
        c = self.commit
        action = c.action
        prefix = ">" if self.selected else " "
        action_str = f"[{action.color}]{action.value:7}[/{action.color}]"
        return f"{prefix} {action_str} {c.short_sha} {c.message[:60]:<60} ({c.author})"


class CommitListView(Vertical):
    """Scrollable list of commits."""

    cursor = reactive(0)
    _commit_list: CommitList | None = None

    def set_commits(self, commit_list: CommitList) -> None:
        self._commit_list = commit_list
        self.cursor = 0
        self._refresh_rows()

    def _refresh_rows(self) -> None:
        """Re-render all commit rows."""
        self.remove_children()
        if self._commit_list:
            for i, commit in enumerate(self._commit_list.commits):
                self.mount(CommitRow(commit, i, selected=(i == self.cursor)))

    def watch_cursor(self, old: int, new: int) -> None:
        self._refresh_rows()

    def move_cursor_up(self) -> None:
        if self._commit_list and self.cursor > 0:
            self.cursor -= 1

    def move_cursor_down(self) -> None:
        if self._commit_list and self.cursor < len(self._commit_list) - 1:
            self.cursor += 1

    def move_commit_up(self) -> None:
        if self._commit_list and self._commit_list.move_up(self.cursor):
            self.cursor -= 1

    def move_commit_down(self) -> None:
        if self._commit_list and self._commit_list.move_down(self.cursor):
            self.cursor += 1

    def cycle_action(self) -> None:
        if self._commit_list:
            self._commit_list.cycle_action(self.cursor)
            self._refresh_rows()

    def set_action(self, action: RebaseAction) -> None:
        if self._commit_list:
            self._commit_list.set_action(self.cursor, action)
            self._refresh_rows()


class StatusBar(Static):
    """Status bar showing summary and validation."""

    def update_status(self, commit_list: CommitList) -> None:
        summary = commit_list.summary()
        parts = [f"{k}: {v}" for k, v in sorted(summary.items())]
        errors = commit_list.validate()
        if errors:
            self.update(f"[red]Error: {errors[0]}[/red]")
        else:
            self.update(f"[dim]{' | '.join(parts)} | Total: {len(commit_list)}[/dim]")


class OrigamiApp(App):
    """Interactive rebase TUI application."""

    TITLE = "git-origami"
    CSS = """
    Screen {
        background: $surface;
    }
    CommitListView {
        height: 1fr;
        padding: 1;
    }
    CommitRow {
        height: 1;
    }
    StatusBar {
        height: 1;
        dock: bottom;
        padding: 0 1;
        background: $primary-background;
    }
    #help-bar {
        height: 2;
        dock: bottom;
        padding: 0 1;
        background: $primary-background;
        color: $text-muted;
    }
    """

    BINDINGS = [
        Binding("up,k", "cursor_up", "Up"),
        Binding("down,j", "cursor_down", "Down"),
        Binding("shift+up,K", "move_up", "Move Up"),
        Binding("shift+down,J", "move_down", "Move Down"),
        Binding("space", "cycle_action", "Cycle Action"),
        Binding("p", "set_pick", "Pick"),
        Binding("r", "set_reword", "Reword"),
        Binding("e", "set_edit", "Edit"),
        Binding("s", "set_squash", "Squash"),
        Binding("f", "set_fixup", "Fixup"),
        Binding("d", "set_drop", "Drop"),
        Binding("enter", "execute", "Execute Rebase"),
        Binding("escape,q", "quit", "Quit"),
    ]

    def __init__(self, commit_list: CommitList, base_ref: str, dry_run: bool = False) -> None:
        super().__init__()
        self._commit_list = commit_list
        self._base_ref = base_ref
        self._dry_run = dry_run
        self._result: tuple[bool, str] | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Label(
            "[bold]Keys:[/bold] [green]p[/green]ick [yellow]r[/yellow]eword "
            "[cyan]e[/cyan]dit [magenta]s[/magenta]quash [blue]f[/blue]ixup "
            "[red]d[/red]rop | [bold]Space[/bold]=cycle | "
            "[bold]Shift+Up/Down[/bold]=reorder | [bold]Enter[/bold]=execute | "
            "[bold]q[/bold]=quit",
            id="help-bar",
        )
        yield CommitListView()
        yield StatusBar()
        yield Footer()

    def on_mount(self) -> None:
        view = self.query_one(CommitListView)
        view.set_commits(self._commit_list)
        self._update_status()

    def _update_status(self) -> None:
        status = self.query_one(StatusBar)
        status.update_status(self._commit_list)

    def action_cursor_up(self) -> None:
        self.query_one(CommitListView).move_cursor_up()
        self._update_status()

    def action_cursor_down(self) -> None:
        self.query_one(CommitListView).move_cursor_down()
        self._update_status()

    def action_move_up(self) -> None:
        self.query_one(CommitListView).move_commit_up()
        self._update_status()

    def action_move_down(self) -> None:
        self.query_one(CommitListView).move_commit_down()
        self._update_status()

    def action_cycle_action(self) -> None:
        self.query_one(CommitListView).cycle_action()
        self._update_status()

    def action_set_pick(self) -> None:
        self.query_one(CommitListView).set_action(RebaseAction.PICK)
        self._update_status()

    def action_set_reword(self) -> None:
        self.query_one(CommitListView).set_action(RebaseAction.REWORD)
        self._update_status()

    def action_set_edit(self) -> None:
        self.query_one(CommitListView).set_action(RebaseAction.EDIT)
        self._update_status()

    def action_set_squash(self) -> None:
        self.query_one(CommitListView).set_action(RebaseAction.SQUASH)
        self._update_status()

    def action_set_fixup(self) -> None:
        self.query_one(CommitListView).set_action(RebaseAction.FIXUP)
        self._update_status()

    def action_set_drop(self) -> None:
        self.query_one(CommitListView).set_action(RebaseAction.DROP)
        self._update_status()

    def action_execute(self) -> None:
        errors = self._commit_list.validate()
        if errors:
            status = self.query_one(StatusBar)
            status.update(f"[red]Cannot execute: {errors[0]}[/red]")
            return

        self._result = (True, "execute")
        self.exit(result=self._commit_list)

    def action_quit(self) -> None:
        self._result = (False, "cancelled")
        self.exit(result=None)
