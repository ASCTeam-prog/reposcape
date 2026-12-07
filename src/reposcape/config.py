from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Config:
    source: str
    output: Path | None = None
    ref: str | None = None
    loc_mode: str = "auto"
    max_files: int = 10_000
    max_file_mb: float = 2.0
    max_archive_mb: float = 100.0
    max_total_mb: float = 200.0
    excludes: tuple[str, ...] = ()
    includes: tuple[str, ...] = ()
    district_depth: int = 3
    height_metric: str = "loc"
    theme: str = "neon"
    self_contained: bool = False
    open_browser: bool = False
    top_languages: int = 14
    token: str | None = field(default=None, repr=False, compare=False)
    min_height: float = 0.7
    max_height: float = 22.0
    site_size: float = 100.0

    @property
    def max_file_bytes(self) -> int:
        return int(self.max_file_mb * 1024 * 1024)

    @property
    def max_archive_bytes(self) -> int:
        return int(self.max_archive_mb * 1024 * 1024)

    @property
    def max_total_bytes(self) -> int:
        return int(self.max_total_mb * 1024 * 1024)
