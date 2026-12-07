from __future__ import annotations
from contextlib import contextmanager
from collections import Counter
from pathlib import Path
from typing import Iterator

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from reposcape.models import Layout, RepoSnapshot


class ConsoleUI:
    def __init__(self, quiet: bool = False) -> None:
        self.console = Console(quiet=quiet)
        self.error_console = Console(stderr=True)

    def info(self, message: str) -> None:
        self.console.print(message)

    def warning(self, message: str) -> None:
        self.console.print(f"[yellow]warning:[/yellow] {escape(message)}")

    def error(self, message: str) -> None:
        self.error_console.print(
            f"[bold red]error:[/bold red] {escape(message)}"
        )

    def detail(self, message: str) -> None:
        self.console.print(f"[dim]{escape(message)}[/dim]")

    @contextmanager
    def stage(self, message: str) -> Iterator[None]:
        with self.console.status(
            f"[cyan]{escape(message)}[/cyan]",
            spinner="dots",
        ):
            yield

    def summary(
        self,
        snapshot: RepoSnapshot,
        layout: Layout,
        output: Path,
        api_calls: int,
        max_files: int,
    ) -> None:
        table = Table(
            title="[bold cyan]RepoScape city complete[/bold cyan]",
            show_header=False,
            border_style="cyan",
            pad_edge=False,
        )
        table.add_column("Field", style="bold #67e8f9", no_wrap=True)
        table.add_column("Value", style="#e0f2fe")

        table.add_row("Source", escape(snapshot.label))
        table.add_row("Type", snapshot.kind)
        if snapshot.ref:
            table.add_row("Ref", escape(snapshot.ref))
        table.add_row("Files in scene", f"{len(layout.buildings):,}")
        table.add_row("LOC", f"{layout.total_loc:,} ({layout.loc_mode})")
        table.add_row("Size", self._human_size(layout.total_size))
        table.add_row("Languages", f"{len(layout.language_totals):,}")
        table.add_row("Districts", f"{len(layout.districts):,}")
        table.add_row("Files considered", f"{snapshot.total_seen:,}")
        table.add_row("Skipped", f"{len(layout.skipped):,}")
        if api_calls:
            table.add_row("GitHub API calls", f"{api_calls}")
        if len(snapshot.files) >= max_files:
            table.add_row("File limit", f"{max_files:,}")
        table.add_row("HTML", escape(str(output)))
        self.console.print()
        self.console.print(table)

        if layout.skipped:
            reasons = Counter(item.reason for item in layout.skipped)
            top = ", ".join(
                f"{reason} ({count:,})"
                for reason, count in reasons.most_common(5)
            )
            self.console.print(f"[dim]Skipped reasons: {escape(top)}[/dim]")

        if layout.warnings:
            for warning in layout.warnings:
                self.warning(warning)

    @staticmethod
    def _human_size(size: int) -> str:
        value = float(size)
        for unit in ("B", "KB", "MB", "GB"):
            if value < 1024.0 or unit == "GB":
                return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
            value /= 1024.0
        return f"{value:.1f} GB"
