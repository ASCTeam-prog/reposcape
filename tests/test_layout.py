from __future__ import annotations

import math
import random

from reposcape.config import Config
from reposcape.layout.squarify import layout_city, squarify
from reposcape.models import FileRecord, Rect, RepoSnapshot


def make_file(path: str, size: int, loc: int, language: str = "Python") -> FileRecord:
    return FileRecord(path=path, size=size, language=language, loc=loc)


def test_squarify_partitions_without_overlap() -> None:
    items = [("a", 10), ("b", 7), ("c", 5), ("d", 3), ("e", 1), ("f", 12)]
    rect = Rect(0, 0, 100, 100)
    placed = squarify(items, rect)

    assert [item for item, _ in placed] == sorted(
        [item for item, _ in items],
        key=lambda item: (-dict(items)[item], str(item)),
    )
    assert math.isclose(sum(area.area for _, area in placed), rect.area, rel_tol=1e-9)

    for _, cell in placed:
        assert rect.contains(cell)
        assert cell.width > 0
        assert cell.height > 0

    for index, (_, first) in enumerate(placed):
        for _, second in placed[index + 1 :]:
            assert not first.intersects(second)


def test_squarify_stress_has_no_overlaps() -> None:
    generator = random.Random(42)
    items = [
        (f"item-{index}", generator.uniform(0.01, 1000.0))
        for index in range(200)
    ]
    rect = Rect(0, 0, 120, 80)
    placed = squarify(items, rect)

    assert len(placed) == len(items)
    assert math.isclose(
        sum(area.area for _, area in placed),
        rect.area,
        rel_tol=1e-8,
        abs_tol=1e-7,
    )
    for _, cell in placed:
        assert cell.width > 0
        assert cell.height > 0
        assert rect.contains(cell)
    for index, (_, first) in enumerate(placed):
        for _, second in placed[index + 1 :]:
            assert not first.intersects(second)


def test_squarify_single_item_fills_rect() -> None:
    rect = Rect(5, 8, 40, 20)
    placed = squarify([("only", 1.0)], rect)
    assert len(placed) == 1
    cell = placed[0][1]
    assert math.isclose(cell.x, rect.x)
    assert math.isclose(cell.y, rect.y)
    assert math.isclose(cell.width, rect.width)
    assert math.isclose(cell.height, rect.height)


def test_layout_keeps_buildings_inside_districts_and_apart() -> None:
    files = [
        make_file("src/app.py", 1000, 100),
        make_file("src/lib/util.py", 400, 20),
        make_file("tests/test_app.py", 300, 30),
        make_file("README.md", 100, 5, "Markdown"),
    ]
    snapshot = RepoSnapshot(label="demo", kind="local", files=files, loc_mode="exact")
    config = Config(source="demo", max_files=100, district_depth=1)

    layout = layout_city(snapshot, config)

    assert len(layout.buildings) == 4
    assert len(layout.districts) == 3
    assert {district.path for district in layout.districts} == {
        "(root)",
        "src",
        "tests",
    }
    assert math.isclose(sum(building.loc_share for building in layout.buildings), 100.0)

    for district in layout.districts:
        assert district.rect.contains(district.platform)
        for building in district.buildings:
            assert district.platform.contains(building.rect)
            assert building.z0 >= layout.platform_height
            assert config.min_height <= building.height <= config.max_height

    for index, first in enumerate(layout.buildings):
        for second in layout.buildings[index + 1 :]:
            assert not first.rect.intersects(second.rect)


def test_layout_builds_nested_raising_terraces() -> None:
    files = [
        make_file("README.md", 100, 5, "Markdown"),
        make_file("src/app.py", 1000, 100),
        make_file("src/lib/util.py", 400, 20),
        make_file("src/lib/core/deep.py", 500, 80),
        make_file("tests/test_app.py", 300, 30),
    ]
    snapshot = RepoSnapshot(label="demo", kind="local", files=files, loc_mode="exact")
    config = Config(source="demo", district_depth=3)

    layout = layout_city(snapshot, config)
    by_path = {district.path: district for district in layout.districts}

    assert layout.district_depth == 3
    assert set(by_path) == {
        "(root)",
        "src",
        "src/lib",
        "src/lib/core",
        "tests",
    }
    assert by_path["src"].level == 1
    assert by_path["src/lib"].level == 2
    assert by_path["src/lib/core"].level == 3
    assert by_path["src/lib"].parent == "src"
    assert by_path["src/lib/core"].parent == "src/lib"
    assert "src/lib" in by_path["src"].children
    assert "src/lib/core" in by_path["src/lib"].children

    for path in ("src/lib", "src/lib/core"):
        child = by_path[path]
        parent = by_path[child.parent or ""]
        assert parent.platform.contains(child.platform)
        assert child.z0 >= parent.z0 + parent.height - 1e-9
        assert child.height < parent.height

    nested_buildings = [
        building
        for building in layout.buildings
        if building.district in {"src/lib", "src/lib/core"}
    ]
    assert nested_buildings
    assert all(building.z0 > layout.platform_height for building in nested_buildings)

    for district in layout.districts:
        for building in district.buildings:
            assert district.platform.contains(building.rect)

    for index, first in enumerate(layout.buildings):
        for second in layout.buildings[index + 1 :]:
            assert not first.rect.intersects(second.rect)


def test_layout_is_deterministic() -> None:
    files = [
        make_file(f"src/module_{index:02d}.py", 100 + index * 17, 10 + index)
        for index in range(20)
    ]
    snapshot = RepoSnapshot(label="demo", kind="local", files=files, loc_mode="exact")
    config = Config(source="demo")

    first = layout_city(snapshot, config)
    second = layout_city(snapshot, config)

    first_data = [
        (building.path, building.rect, building.height)
        for building in first.buildings
    ]
    second_data = [
        (building.path, building.rect, building.height)
        for building in second.buildings
    ]
    assert first_data == second_data


def test_layout_handles_zero_size_files() -> None:
    files = [
        make_file("src/empty.py", 0, 0),
        make_file("src/real.py", 100, 10),
    ]
    snapshot = RepoSnapshot(label="demo", kind="local", files=files, loc_mode="exact")
    layout = layout_city(snapshot, Config(source="demo"))

    assert len(layout.buildings) == 2
    assert all(building.rect.width > 0 for building in layout.buildings)
    assert all(building.height >= layout.platform_height for building in layout.buildings)
