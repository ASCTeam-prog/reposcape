from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

EPSILON = 1e-9


@dataclass(frozen=True, slots=True)
class Rect:
    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def top(self) -> float:
        return self.y + self.height

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)

    def inset(self, amount: float) -> Rect:
        amount = max(0.0, min(amount, self.width / 2.0, self.height / 2.0))
        return Rect(
            self.x + amount,
            self.y + amount,
            max(0.0, self.width - 2.0 * amount),
            max(0.0, self.height - 2.0 * amount),
        )

    def contains(self, other: Rect, epsilon: float = EPSILON) -> bool:
        return (
            other.x >= self.x - epsilon
            and other.y >= self.y - epsilon
            and other.right <= self.right + epsilon
            and other.top <= self.top + epsilon
        )

    def intersects(self, other: Rect, epsilon: float = EPSILON) -> bool:
        return (
            self.x < other.right - epsilon
            and self.right > other.x + epsilon
            and self.y < other.top - epsilon
            and self.top > other.y + epsilon
        )


@dataclass(frozen=True, slots=True)
class SkippedFile:
    path: str
    reason: str


@dataclass(slots=True)
class FileRecord:
    path: str
    size: int
    language: str
    loc: int
    loc_estimated: bool = False
    snippet: str = ""


@dataclass(slots=True)
class RepoSnapshot:
    label: str
    kind: str
    ref: str | None = None
    files: list[FileRecord] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)
    loc_mode: str = "exact"
    api_calls: int = 0
    total_seen: int = 0

    @property
    def total_loc(self) -> int:
        return sum(file.loc for file in self.files)

    @property
    def total_size(self) -> int:
        return sum(file.size for file in self.files)

    def add_warning(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)


@dataclass(slots=True)
class Building:
    path: str
    district: str
    rect: Rect
    z0: float
    height: float
    language: str
    loc: int
    size: int
    loc_estimated: bool = False
    loc_share: float = 0.0
    shape: str = "classic"


@dataclass(slots=True)
class District:
    path: str
    label: str
    rect: Rect
    platform: Rect
    buildings: list[Building] = field(default_factory=list)
    total_loc: int = 0
    total_size: int = 0
    level: int = 1
    parent: str | None = None
    z0: float = 0.0
    height: float = 0.55
    children: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Layout:
    districts: list[District]
    buildings: list[Building]
    bounds: Rect
    repo_label: str
    loc_mode: str
    total_loc: int
    total_size: int
    language_totals: dict[str, int]
    skipped: list[SkippedFile] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source_kind: str = "local"
    platform_height: float = 0.55
    district_depth: int = 1
