from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from rich.markup import escape

from reposcape import __version__
from reposcape.config import Config
from reposcape.errors import RateLimitError, RepoScapeError, UsageError
from reposcape.pipeline import run
from reposcape.ui.console import ConsoleUI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reposcape",
        description=(
            "Turn a GitHub repository or local folder into an interactive "
            "3D code city."
        ),
    )
    parser.add_argument("source", help="GitHub URL or local directory")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Output HTML file (default: reposcape_<name>.html)",
    )
    parser.add_argument(
        "--ref",
        help="GitHub branch, tag, or commit (default: repository default branch)",
    )
    parser.add_argument(
        "--loc-mode",
        choices=("auto", "estimate", "exact"),
        default="auto",
        help=(
            "LOC source mode: estimate from file sizes, count exact lines, "
            "or choose automatically (default: auto)"
        ),
    )
    parser.add_argument(
        "--max-files",
        type=int,
        default=10_000,
        help="Maximum number of files in the city (default: 10000)",
    )
    parser.add_argument(
        "--max-file-mb",
        type=float,
        default=2.0,
        help="Maximum size of an individual file in MB (default: 2)",
    )
    parser.add_argument(
        "--max-archive-mb",
        type=float,
        default=100.0,
        help="Maximum GitHub archive size in MB (default: 100)",
    )
    parser.add_argument(
        "--max-total-mb",
        type=float,
        default=200.0,
        help="Maximum total downloaded content in MB (default: 200)",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="Exclude a path glob (repeatable)",
    )
    parser.add_argument(
        "--include",
        action="append",
        default=[],
        metavar="GLOB",
        help="Only include matching path globs (repeatable)",
    )
    parser.add_argument(
        "--district-depth",
        type=int,
        choices=(1, 2, 3),
        default=3,
        help="District nesting depth (default: 3)",
    )
    parser.add_argument(
        "--height-metric",
        choices=("loc", "bytes"),
        default="loc",
        help="Building height metric (default: loc)",
    )
    parser.add_argument(
        "--theme",
        default="neon",
        choices=("neon",),
        help="Visual theme (default: neon)",
    )
    parser.add_argument(
        "--top-languages",
        type=int,
        default=14,
        help="Languages shown separately in the legend (default: 14)",
    )
    parser.add_argument(
        "--min-height",
        type=float,
        default=0.7,
        help="Minimum building height (default: 0.7)",
    )
    parser.add_argument(
        "--max-height",
        type=float,
        default=22.0,
        help="Maximum building height (default: 22)",
    )
    parser.add_argument(
        "--self-contained",
        action="store_true",
        help="Embed plotly.js for offline use",
    )
    open_group = parser.add_mutually_exclusive_group()
    open_group.add_argument(
        "--open",
        dest="open_browser",
        action="store_true",
        help="Open the generated HTML in the default browser",
    )
    open_group.add_argument(
        "--no-open",
        dest="open_browser",
        action="store_false",
        help="Do not open the browser (default)",
    )
    parser.set_defaults(open_browser=False)
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress progress and summary output",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show tracebacks for unexpected errors",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _validate(args: argparse.Namespace) -> None:
    if args.max_files <= 0:
        raise UsageError("--max-files must be positive")
    if args.max_file_mb <= 0:
        raise UsageError("--max-file-mb must be positive")
    if args.max_archive_mb <= 0:
        raise UsageError("--max-archive-mb must be positive")
    if args.max_total_mb <= 0:
        raise UsageError("--max-total-mb must be positive")
    if args.top_languages <= 0:
        raise UsageError("--top-languages must be positive")
    if args.min_height <= 0:
        raise UsageError("--min-height must be positive")
    if args.max_height < args.min_height:
        raise UsageError("--max-height must be at least --min-height")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    ui = ConsoleUI(quiet=args.quiet)

    try:
        _validate(args)
        config = Config(
            source=args.source,
            output=args.output,
            ref=args.ref,
            loc_mode=args.loc_mode,
            max_files=args.max_files,
            max_file_mb=args.max_file_mb,
            max_archive_mb=args.max_archive_mb,
            max_total_mb=args.max_total_mb,
            excludes=tuple(args.exclude),
            includes=tuple(args.include),
            district_depth=args.district_depth,
            height_metric=args.height_metric,
            theme=args.theme,
            self_contained=args.self_contained,
            open_browser=args.open_browser,
            top_languages=args.top_languages,
            token=os.environ.get("GITHUB_TOKEN"),
            min_height=args.min_height,
            max_height=args.max_height,
        )
        run(config, ui)
    except RateLimitError as exc:
        ui.error(str(exc))
        if exc.reset_epoch:
            reset = datetime.fromtimestamp(exc.reset_epoch).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            ui.info(f"[yellow]Rate limit reset: {escape(reset)} local time[/yellow]")
        return exc.exit_code
    except RepoScapeError as exc:
        ui.error(str(exc))
        return exc.exit_code
    except KeyboardInterrupt:
        ui.error("Interrupted.")
        return 130
    except Exception as exc:
        if args.debug:
            ui.console.print_exception()
        else:
            ui.error(f"Unexpected error: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
