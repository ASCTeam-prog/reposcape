from __future__ import annotations

import pytest

from reposcape.analysis.roles import BUNKER, CLASSIC, HEX_TOWER, OCTAGON_TOWER, STEPPED
from reposcape.config import Config
from reposcape.layout.squarify import layout_city
from reposcape.models import Building, FileRecord, Rect, RepoSnapshot
from reposcape.render.geometry import (
    EdgeData,
    MeshData,
    add_building,
    add_cuboid,
    build_ground_mesh,
    build_platform_mesh,
)


def test_cuboid_mesh_counts_and_bounds() -> None:
    mesh = MeshData()
    add_cuboid(mesh, Rect(0, 0, 2, 3), 1, 5, "#111111", "#222222")

    assert mesh.vertex_count == 20
    assert mesh.triangle_count == 10
    assert len(mesh.colors) == 20
    assert len(mesh.tags) == 20
    assert min(mesh.vertices[0::3]) == 0
    assert max(mesh.vertices[0::3]) == 2
    assert min(mesh.vertices[1::3]) == 0
    assert max(mesh.vertices[1::3]) == 3
    assert min(mesh.vertices[2::3]) == 1
    assert max(mesh.vertices[2::3]) == 5


@pytest.mark.parametrize(
    ("shape", "minimum_triangles"),
    [
        (STEPPED, 30),
        (HEX_TOWER, 16),
        (OCTAGON_TOWER, 22),
        (BUNKER, 10),
        (CLASSIC, 12),
    ],
)
def test_building_shapes_fit_their_site(shape: str, minimum_triangles: int) -> None:
    rect = Rect(10, 20, 8, 6)
    building = Building(
        path=f"src/{shape}.py",
        district="src",
        rect=rect,
        z0=2.0,
        height=9.0,
        language="Python",
        loc=240,
        size=4000,
        shape=shape,
    )
    mesh = MeshData()
    edges = EdgeData()
    add_building(mesh, building, "#111111", "#222222", edges=edges, tag=7)

    assert mesh.triangle_count >= minimum_triangles
    assert mesh.tags == [7] * mesh.vertex_count
    assert len(mesh.colors) == mesh.vertex_count
    assert not edges.is_empty
    assert min(mesh.vertices[0::3]) >= rect.x
    assert max(mesh.vertices[0::3]) <= rect.right
    assert min(mesh.vertices[1::3]) >= rect.y
    assert max(mesh.vertices[1::3]) <= rect.top
    assert min(mesh.vertices[2::3]) >= building.z0
    assert max(mesh.vertices[2::3]) <= building.z0 + building.height


def test_building_and_platform_geometry() -> None:
    snapshot = RepoSnapshot(
        label="demo",
        kind="local",
        files=[
            FileRecord("src/a.py", 100, "Python", 10),
            FileRecord("src/b.py", 200, "Python", 20),
        ],
    )
    layout = layout_city(snapshot, Config(source="demo", district_depth=1))
    mesh = MeshData()
    for index, building in enumerate(layout.buildings):
        add_building(mesh, building, "#111111", "#222222", tag=index)

    assert mesh.vertex_count > 40
    assert mesh.triangle_count > 20
    assert set(mesh.tags) == {0, 1}
    assert build_platform_mesh(layout).vertex_count == 20
    assert build_ground_mesh(layout.bounds).triangle_count == 2
