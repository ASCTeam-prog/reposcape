from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TypeVar

from reposcape.analysis.roles import BUNKER, shape_for_file
from reposcape.analysis.tree import group_by_district
from reposcape.models import (
    Building,
    District,
    FileRecord,
    Layout,
    Rect,
    RepoSnapshot,
)

T = TypeVar("T")

TOP_PLATFORM_HEIGHT = 0.55
BUILDING_FILL = 0.64
PLATFORM_GAP_FACTORS = {1: 0.16, 2: 0.13, 3: 0.11}
PLATFORM_GAP_LIMITS = {1: 2.2, 2: 1.2, 3: 0.8}
PLATFORM_HEIGHTS = {1: 0.55, 2: 0.43, 3: 0.31}


def _worst_ratio(areas: Sequence[float], side: float) -> float:
    total = sum(areas)
    if total <= 0 or side <= 0:
        return math.inf
    worst = 0.0
    for area in areas:
        if area <= 0:
            return math.inf
        first = (side * side * area) / (total * total)
        second = (total * total) / (side * side * area)
        worst = max(worst, first, second)
    return worst


def _layout_row(
    row: list[tuple[T, float]], rect: Rect
) -> tuple[list[tuple[T, Rect]], Rect]:
    total = sum(area for _, area in row)
    if total <= 0 or rect.width <= 0 or rect.height <= 0:
        return [], Rect(0.0, 0.0, 0.0, 0.0)

    placed: list[tuple[T, Rect]] = []
    if rect.width >= rect.height:
        strip_width = min(rect.width, total / rect.height)
        offset = rect.y
        for index, (item, area) in enumerate(row):
            if index == len(row) - 1:
                height = max(0.0, rect.top - offset)
            else:
                height = area / strip_width if strip_width > 0 else 0.0
                height = min(height, max(0.0, rect.top - offset))
            placed.append((item, Rect(rect.x, offset, strip_width, height)))
            offset += height
        remaining = Rect(
            rect.x + strip_width,
            rect.y,
            max(0.0, rect.width - strip_width),
            rect.height,
        )
    else:
        strip_height = min(rect.height, total / rect.width)
        offset = rect.x
        for index, (item, area) in enumerate(row):
            if index == len(row) - 1:
                width = max(0.0, rect.right - offset)
            else:
                width = area / strip_height if strip_height > 0 else 0.0
                width = min(width, max(0.0, rect.right - offset))
            placed.append((item, Rect(offset, rect.y, width, strip_height)))
            offset += width
        remaining = Rect(
            rect.x,
            rect.y + strip_height,
            rect.width,
            max(0.0, rect.height - strip_height),
        )
    return placed, remaining


def squarify(
    items: Sequence[tuple[T, float]], rect: Rect
) -> list[tuple[T, Rect]]:
    weighted = [
        (item, float(weight))
        for item, weight in items
        if float(weight) > 0 and math.isfinite(float(weight))
    ]
    if not weighted or rect.area <= 0:
        return []

    weighted.sort(key=lambda pair: (-pair[1], str(pair[0])))
    total_weight = sum(weight for _, weight in weighted)
    scale = rect.area / total_weight
    pending = [(item, weight * scale) for item, weight in weighted]
    result: list[tuple[T, Rect]] = []
    current = rect

    while pending:
        if current.width <= 0 or current.height <= 0:
            break
        side = current.height if current.width >= current.height else current.width
        row = [pending[0]]
        row_areas = [pending[0][1]]
        index = 1
        while index < len(pending):
            candidate_area = pending[index][1]
            current_worst = _worst_ratio(row_areas, side)
            candidate_worst = _worst_ratio(row_areas + [candidate_area], side)
            if candidate_worst <= current_worst:
                row.append(pending[index])
                row_areas.append(candidate_area)
                index += 1
            else:
                break

        placed, current = _layout_row(row, current)
        result.extend(placed)
        pending = pending[len(row) :]

    return result


def _file_weight(file: FileRecord) -> float:
    return max(1.0, math.sqrt(max(0, file.size)))


def _height_for_metric(
    metric: float,
    cap: float,
    min_height: float,
    max_height: float,
) -> float:
    if metric <= 0 or cap <= 0:
        return min_height
    ratio = math.log1p(metric) / math.log1p(cap)
    ratio = max(0.0, min(1.0, ratio))
    return min_height + (max_height - min_height) * (ratio**0.8)


def _percentile_99(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(0.99 * (len(ordered) - 1)))
    return max(0.0, ordered[index])


def _platform_height(level: int) -> float:
    return PLATFORM_HEIGHTS.get(level, PLATFORM_HEIGHTS[3])


def _platform_inset(rect: Rect, level: int) -> Rect:
    factor = PLATFORM_GAP_FACTORS.get(level, PLATFORM_GAP_FACTORS[3])
    limit = PLATFORM_GAP_LIMITS.get(level, PLATFORM_GAP_LIMITS[3])
    gap = min(limit, min(rect.width, rect.height) * factor)
    return rect.inset(gap)


def _content_inset(rect: Rect) -> Rect:
    pad = min(0.45, max(0.08, min(rect.width, rect.height) * 0.035))
    return rect.inset(pad)


def _footprint(cell: Rect) -> Rect:
    inset_x = cell.width * (1.0 - BUILDING_FILL) / 2.0
    inset_y = cell.height * (1.0 - BUILDING_FILL) / 2.0
    return Rect(
        cell.x + inset_x,
        cell.y + inset_y,
        max(0.0, cell.width - 2.0 * inset_x),
        max(0.0, cell.height - 2.0 * inset_y),
    )


def _district_label(path: str) -> str:
    if path == "(root)":
        return "root"
    return path.rsplit("/", 1)[-1]


def _district_tree(
    files: list[FileRecord],
    depth: int,
) -> tuple[
    dict[str, list[FileRecord]],
    dict[str | None, list[str]],
    dict[str, float],
]:
    groups = group_by_district(files, depth)
    direct_files = {path: list(group) for path, group in groups.items()}
    all_paths: set[str] = set()
    for path in direct_files:
        if path == "(root)":
            continue
        parts = path.split("/")
        for index in range(1, len(parts) + 1):
            all_paths.add("/".join(parts[:index]))

    children: dict[str | None, list[str]] = {None: []}
    for path in sorted(all_paths):
        parent = path.rsplit("/", 1)[0] if "/" in path else None
        children.setdefault(parent, []).append(path)
    if "(root)" in direct_files:
        children[None].append("(root)")

    weights_by_key = {
        path: sum(_file_weight(file) for file in group)
        for path, group in direct_files.items()
    }
    descendant_weights = {path: 0.0 for path in all_paths}
    descendant_weights["(root)"] = weights_by_key.get("(root)", 0.0)
    for path, weight in weights_by_key.items():
        if path == "(root)":
            continue
        parts = path.split("/")
        for index in range(1, len(parts) + 1):
            descendant_weights["/".join(parts[:index])] += weight

    for paths in children.values():
        paths.sort()
    return direct_files, children, descendant_weights


def layout_city(snapshot: RepoSnapshot, config) -> Layout:
    files = snapshot.files
    depth = max(1, min(3, int(config.district_depth)))
    if not files:
        return Layout(
            districts=[],
            buildings=[],
            bounds=Rect(0, 0, config.site_size, config.site_size),
            repo_label=snapshot.label,
            loc_mode=snapshot.loc_mode,
            total_loc=0,
            total_size=0,
            language_totals={},
            skipped=list(snapshot.skipped),
            warnings=list(snapshot.warnings),
            source_kind=snapshot.kind,
            district_depth=depth,
        )

    site = Rect(0.0, 0.0, config.site_size, config.site_size)
    outer_margin = config.site_size * 0.02
    root_area = site.inset(outer_margin)

    direct_files, children, district_weights = _district_tree(files, depth)
    top_paths = list(children.get(None, []))
    top_cells = squarify(
        [(path, district_weights.get(path, 0.0)) for path in top_paths],
        root_area,
    )
    cell_by_path = {path: cell for path, cell in top_cells}

    metric_values = [
        float(file.loc if config.height_metric == "loc" else file.size)
        for file in files
    ]
    metric_cap = _percentile_99(metric_values) or 1.0
    total_loc = sum(file.loc for file in files)

    districts: list[District] = []
    all_buildings: list[Building] = []
    language_totals: dict[str, int] = {}

    def make_building(
        file: FileRecord,
        district: District,
        cell: Rect,
    ) -> Building:
        footprint = _footprint(cell)
        metric = float(file.loc if config.height_metric == "loc" else file.size)
        shape = shape_for_file(file.path, file.language, file.loc)
        height = _height_for_metric(
            metric,
            metric_cap,
            config.min_height,
            config.max_height,
        )
        if shape == BUNKER:
            height = max(config.min_height, height * 0.56)
        return Building(
            path=file.path,
            district=district.path,
            rect=footprint,
            z0=district.z0 + district.height,
            height=height,
            language=file.language,
            loc=file.loc,
            size=file.size,
            loc_estimated=file.loc_estimated,
            loc_share=(file.loc / total_loc * 100.0) if total_loc else 0.0,
            shape=shape,
        )

    def visit(
        path: str,
        cell: Rect,
        level: int,
        parent: str | None,
        base_z: float,
    ) -> District | None:
        if cell.area <= 0:
            return None
        platform = _platform_inset(cell, level)
        if platform.width <= 0 or platform.height <= 0:
            return None
        district = District(
            path=path,
            label=_district_label(path),
            rect=cell,
            platform=platform,
            level=level,
            parent=parent,
            z0=base_z,
            height=_platform_height(level),
        )
        districts.append(district)

        items: list[tuple[tuple[str, object], float]] = []
        for child_path in children.get(path, []):
            items.append((("district", child_path), district_weights.get(child_path, 0.0)))
        for file in direct_files.get(path, []):
            items.append((("file", file), _file_weight(file)))

        content = _content_inset(platform)
        if content.width <= 0 or content.height <= 0:
            content = platform
        placements = squarify(items, content)
        placement_by_path = {
            str(item[1]): placement
            for item, placement in placements
            if item[0] == "district"
        }
        for item, placement in placements:
            kind, value = item
            if kind == "district":
                continue
            file = value
            assert isinstance(file, FileRecord)
            building = make_building(file, district, placement)
            if building.rect.area <= 0:
                continue
            district.buildings.append(building)
            district.total_loc += file.loc
            district.total_size += file.size
            all_buildings.append(building)
            language_totals[file.language] = (
                language_totals.get(file.language, 0) + file.loc
            )

        for child_path in children.get(path, []):
            child_cell = placement_by_path.get(child_path)
            if child_cell is None:
                continue
            child = visit(
                child_path,
                child_cell,
                level + 1,
                path,
                base_z + district.height,
            )
            if child is not None:
                district.children.append(child_path)

        return district

    for path in top_paths:
        cell = cell_by_path.get(path)
        if cell is None:
            continue
        visit(path, cell, 1, None, 0.0)

    all_buildings.sort(key=lambda building: building.path)
    districts.sort(key=lambda district: (district.level, district.path))
    return Layout(
        districts=districts,
        buildings=all_buildings,
        bounds=site,
        repo_label=snapshot.label,
        loc_mode=snapshot.loc_mode,
        total_loc=total_loc,
        total_size=sum(file.size for file in files),
        language_totals=language_totals,
        skipped=list(snapshot.skipped),
        warnings=list(snapshot.warnings),
        source_kind=snapshot.kind,
        platform_height=TOP_PLATFORM_HEIGHT,
        district_depth=depth,
    )
