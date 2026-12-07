from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reposcape.analysis.filtering import limit_snapshot_files
from reposcape.config import Config
from reposcape.errors import DataError, UsageError
from reposcape.layout.squarify import layout_city
from reposcape.models import Layout, RepoSnapshot
from reposcape.render.export import default_output_path, open_in_browser, write_html
from reposcape.render.payload import build_city_payload
from reposcape.render.scene import build_figure
from reposcape.sources.base import Source
from reposcape.sources.github import GitHubSource, parse_github_url
from reposcape.sources.local import LocalSource
from reposcape.ui.console import ConsoleUI


@dataclass(slots=True)
class PipelineResult:
    snapshot: RepoSnapshot
    layout: Layout
    output: Path


def create_source(source: str) -> Source:
    path = Path(source).expanduser()
    if path.exists():
        return LocalSource(path)
    parsed = parse_github_url(source)
    if parsed is not None:
        return GitHubSource(parsed)
    raise UsageError(
        f"Source is neither an existing path nor a GitHub URL: {source}"
    )


def run(config: Config, ui: ConsoleUI | None = None) -> PipelineResult:
    ui = ui or ConsoleUI()
    source = create_source(config.source)

    with ui.stage("Reading repository..."):
        snapshot = source.load(config)

    limit_snapshot_files(snapshot, config.max_files)
    if not snapshot.files:
        reasons = ", ".join(sorted({item.reason for item in snapshot.skipped}))
        suffix = f" ({reasons})" if reasons else ""
        raise DataError(f"No text files suitable for the city were found{suffix}.")

    with ui.stage("Packing districts and buildings..."):
        layout = layout_city(snapshot, config)

    if not layout.buildings:
        raise DataError("Layout produced no buildings; try increasing limits.")

    with ui.stage("Building the 3D scene..."):
        figure = build_figure(layout, config)
        payload = build_city_payload(layout, snapshot, config)

    output = config.output or default_output_path(config.source)
    with ui.stage("Writing HTML..."):
        output = write_html(figure, output, config, payload)

    if config.open_browser:
        open_in_browser(output)

    ui.summary(
        snapshot,
        layout,
        output,
        api_calls=snapshot.api_calls,
        max_files=config.max_files,
    )
    return PipelineResult(snapshot=snapshot, layout=layout, output=output)
