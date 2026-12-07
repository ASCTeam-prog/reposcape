from __future__ import annotations

import math
from dataclasses import dataclass, field

from reposcape.analysis.roles import (
    BUNKER,
    CLASSIC,
    HEX_TOWER,
    OCTAGON_TOWER,
    STEPPED,
)
from reposcape.models import Building, Layout, Rect
from reposcape.render.palette import (
    ground_color,
    platform_side_color,
    platform_top_color,
)

Point3 = tuple[float, float, float]


@dataclass(slots=True)
class MeshData:
    vertices: list[float] = field(default_factory=list)
    colors: list[str] = field(default_factory=list)
    tags: list[int] = field(default_factory=list)
    i: list[int] = field(default_factory=list)
    j: list[int] = field(default_factory=list)
    k: list[int] = field(default_factory=list)

    @property
    def vertex_count(self) -> int:
        return len(self.vertices) // 3

    @property
    def triangle_count(self) -> int:
        return len(self.i)

    @property
    def is_empty(self) -> bool:
        return not self.i

    def add_triangle(
        self,
        vertices: list[Point3],
        color: str,
        tag: int = -1,
    ) -> None:
        if len(vertices) != 3:
            raise ValueError("A triangle must have exactly three vertices")
        base = self.vertex_count
        for x, y, z in vertices:
            self.vertices.extend((x, y, z))
            self.colors.append(color)
            self.tags.append(tag)
        self.i.append(base)
        self.j.append(base + 1)
        self.k.append(base + 2)

    def add_quad(
        self,
        vertices: list[Point3],
        color: str,
        tag: int = -1,
    ) -> None:
        if len(vertices) != 4:
            raise ValueError("A quad must have exactly four vertices")
        base = self.vertex_count
        for x, y, z in vertices:
            self.vertices.extend((x, y, z))
            self.colors.append(color)
            self.tags.append(tag)
        self.i.extend((base, base))
        self.j.extend((base + 1, base + 2))
        self.k.extend((base + 2, base + 3))


@dataclass(slots=True)
class EdgeData:
    xs: list[float | None] = field(default_factory=list)
    ys: list[float | None] = field(default_factory=list)
    zs: list[float | None] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.xs

    def add_segment(self, start: Point3, end: Point3) -> None:
        self.xs.extend((start[0], end[0], None))
        self.ys.extend((start[1], end[1], None))
        self.zs.extend((start[2], end[2], None))

    def add_loop(self, points: list[Point3]) -> None:
        if len(points) < 2:
            return
        for index, point in enumerate(points):
            self.xs.append(point[0])
            self.ys.append(point[1])
            self.zs.append(point[2])
            if index == len(points) - 1:
                self.xs.append(points[0][0])
                self.ys.append(points[0][1])
                self.zs.append(points[0][2])
                self.xs.append(None)
                self.ys.append(None)
                self.zs.append(None)

    def add_vertical_edges(self, points: list[Point3], z_bottom: float, z_top: float) -> None:
        for x, y, _ in points:
            self.add_segment((x, y, z_bottom), (x, y, z_top))


@dataclass(slots=True)
class DistrictLabel:
    x: float
    y: float
    z: float
    text: str
    level: int


def _rect_points(rect: Rect, z: float) -> list[Point3]:
    return [
        (rect.x, rect.y, z),
        (rect.right, rect.y, z),
        (rect.right, rect.top, z),
        (rect.x, rect.top, z),
    ]


def _add_walls(
    mesh: MeshData,
    rect: Rect,
    z0: float,
    z1: float,
    wall_color: str,
    tag: int = -1,
) -> None:
    x0, y0 = rect.x, rect.y
    x1, y1 = rect.right, rect.top
    mesh.add_quad(
        [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        wall_color,
        tag,
    )
    mesh.add_quad(
        [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
        wall_color,
        tag,
    )
    mesh.add_quad(
        [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
        wall_color,
        tag,
    )
    mesh.add_quad(
        [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
        wall_color,
        tag,
    )


def add_cuboid(
    mesh: MeshData,
    rect: Rect,
    z0: float,
    z1: float,
    wall_color: str,
    roof_color: str,
    tag: int = -1,
) -> None:
    _add_walls(mesh, rect, z0, z1, wall_color, tag)
    mesh.add_quad(_rect_points(rect, z1), roof_color, tag)


def _add_box_edges(
    edges: EdgeData,
    rect: Rect,
    z0: float,
    z1: float,
    *,
    base: bool = True,
) -> None:
    top_points = _rect_points(rect, z1 + 0.012)
    edges.add_loop(top_points)
    if base:
        edges.add_loop(_rect_points(rect, z0 + 0.008))
    edges.add_vertical_edges(top_points, z0, z1 + 0.012)


def _add_gable_roof(
    mesh: MeshData,
    rect: Rect,
    eave_z: float,
    top_z: float,
    roof_color: str,
    tag: int,
) -> None:
    if rect.width >= rect.height:
        ridge_y = rect.y + rect.height / 2.0
        mesh.add_quad(
            [
                (rect.x, rect.y, eave_z),
                (rect.right, rect.y, eave_z),
                (rect.right, ridge_y, top_z),
                (rect.x, ridge_y, top_z),
            ],
            roof_color,
            tag,
        )
        mesh.add_quad(
            [
                (rect.right, rect.top, eave_z),
                (rect.x, rect.top, eave_z),
                (rect.x, ridge_y, top_z),
                (rect.right, ridge_y, top_z),
            ],
            roof_color,
            tag,
        )
        mesh.add_triangle(
            [
                (rect.x, rect.top, eave_z),
                (rect.x, rect.y, eave_z),
                (rect.x, ridge_y, top_z),
            ],
            roof_color,
            tag,
        )
        mesh.add_triangle(
            [
                (rect.right, rect.y, eave_z),
                (rect.right, rect.top, eave_z),
                (rect.right, ridge_y, top_z),
            ],
            roof_color,
            tag,
        )
    else:
        ridge_x = rect.x + rect.width / 2.0
        mesh.add_quad(
            [
                (rect.x, rect.top, eave_z),
                (rect.x, rect.y, eave_z),
                (ridge_x, rect.y, top_z),
                (ridge_x, rect.top, top_z),
            ],
            roof_color,
            tag,
        )
        mesh.add_quad(
            [
                (rect.right, rect.y, eave_z),
                (rect.right, rect.top, eave_z),
                (ridge_x, rect.top, top_z),
                (ridge_x, rect.y, top_z),
            ],
            roof_color,
            tag,
        )
        mesh.add_triangle(
            [
                (rect.x, rect.y, eave_z),
                (rect.right, rect.y, eave_z),
                (ridge_x, rect.y, top_z),
            ],
            roof_color,
            tag,
        )
        mesh.add_triangle(
            [
                (rect.right, rect.top, eave_z),
                (rect.x, rect.top, eave_z),
                (ridge_x, rect.top, top_z),
            ],
            roof_color,
            tag,
        )


def _add_gable_edges(
    edges: EdgeData,
    rect: Rect,
    eave_z: float,
    top_z: float,
) -> None:
    if rect.width >= rect.height:
        ridge_y = rect.y + rect.height / 2.0
        edges.add_segment((rect.x, ridge_y, top_z), (rect.right, ridge_y, top_z))
        for x in (rect.x, rect.right):
            edges.add_segment((x, rect.y, eave_z), (x, ridge_y, top_z))
            edges.add_segment((x, rect.top, eave_z), (x, ridge_y, top_z))
    else:
        ridge_x = rect.x + rect.width / 2.0
        edges.add_segment((ridge_x, rect.y, top_z), (ridge_x, rect.top, top_z))
        for y in (rect.y, rect.top):
            edges.add_segment((rect.x, y, eave_z), (ridge_x, y, top_z))
            edges.add_segment((rect.right, y, eave_z), (ridge_x, y, top_z))


def _add_stepped(
    mesh: MeshData,
    edges: EdgeData | None,
    building: Building,
    wall_color: str,
    roof_color: str,
    tag: int,
) -> None:
    z = building.z0
    top = building.z0 + building.height
    tier_fractions = (0.48, 0.27, 0.15)
    tier_rect = building.rect
    for fraction in tier_fractions:
        tier_height = building.height * fraction
        add_cuboid(mesh, tier_rect, z, z + tier_height, wall_color, roof_color, tag)
        if edges:
            _add_box_edges(edges, tier_rect, z, z + tier_height)
        z += tier_height
        inset = min(tier_rect.width, tier_rect.height) * 0.14
        tier_rect = tier_rect.inset(inset)

    if top > z and tier_rect.width > 0 and tier_rect.height > 0:
        spire_width = max(0.035, min(tier_rect.width, tier_rect.height) * 0.12)
        spire = Rect(
            tier_rect.x + (tier_rect.width - spire_width) / 2.0,
            tier_rect.y + (tier_rect.height - spire_width) / 2.0,
            spire_width,
            spire_width,
        )
        add_cuboid(mesh, spire, z, top, wall_color, roof_color, tag)
        if edges:
            _add_box_edges(edges, spire, z, top)


def _add_classic(
    mesh: MeshData,
    edges: EdgeData | None,
    building: Building,
    wall_color: str,
    roof_color: str,
    tag: int,
) -> None:
    eave_height = building.height * 0.72
    eave_z = building.z0 + eave_height
    top_z = building.z0 + building.height
    add_cuboid(
        mesh,
        building.rect,
        building.z0,
        eave_z,
        wall_color,
        wall_color,
        tag,
    )
    _add_gable_roof(mesh, building.rect, eave_z, top_z, roof_color, tag)
    if edges:
        _add_box_edges(edges, building.rect, building.z0, eave_z)
        _add_gable_edges(edges, building.rect, eave_z, top_z)


def _add_bunker(
    mesh: MeshData,
    edges: EdgeData | None,
    building: Building,
    wall_color: str,
    roof_color: str,
    tag: int,
) -> None:
    base = building.rect
    top = building.z0 + building.height
    inset = min(base.width, base.height) * 0.22
    cap = base.inset(inset)
    z0 = building.z0
    x0, y0 = base.x, base.y
    x1, y1 = base.right, base.top
    tx0, ty0 = cap.x, cap.y
    tx1, ty1 = cap.right, cap.top
    mesh.add_quad([(x0, y0, z0), (x1, y0, z0), (tx1, ty0, top), (tx0, ty0, top)], wall_color, tag)
    mesh.add_quad([(x1, y1, z0), (x0, y1, z0), (tx0, ty1, top), (tx1, ty1, top)], wall_color, tag)
    mesh.add_quad([(x0, y1, z0), (x0, y0, z0), (tx0, ty0, top), (tx0, ty1, top)], wall_color, tag)
    mesh.add_quad([(x1, y0, z0), (x1, y1, z0), (tx1, ty1, top), (tx1, ty0, top)], wall_color, tag)
    mesh.add_quad(_rect_points(cap, top), roof_color, tag)

    if edges:
        edges.add_loop(_rect_points(base, z0 + 0.008))
        edges.add_loop(_rect_points(cap, top + 0.012))
        for base_point, cap_point in zip(
            _rect_points(base, z0),
            _rect_points(cap, top),
        ):
            edges.add_segment(base_point, cap_point)


def _polygon_points(rect: Rect, sides: int, z: float) -> list[Point3]:
    center_x = rect.x + rect.width / 2.0
    center_y = rect.y + rect.height / 2.0
    radius_x = rect.width / 2.0
    radius_y = rect.height / 2.0
    offset = math.pi / sides
    return [
        (
            center_x + radius_x * math.cos(2.0 * math.pi * index / sides + offset),
            center_y + radius_y * math.sin(2.0 * math.pi * index / sides + offset),
            z,
        )
        for index in range(sides)
    ]


def _add_prism(
    mesh: MeshData,
    edges: EdgeData | None,
    building: Building,
    wall_color: str,
    roof_color: str,
    tag: int,
    sides: int,
) -> None:
    z0 = building.z0
    z1 = building.z0 + building.height
    bottom = _polygon_points(building.rect, sides, z0)
    top_ring = _polygon_points(building.rect, sides, z1)
    for index in range(sides):
        next_index = (index + 1) % sides
        mesh.add_quad(
            [bottom[index], bottom[next_index], top_ring[next_index], top_ring[index]],
            wall_color,
            tag,
        )
        mesh.add_triangle(
            [
                (building.rect.x + building.rect.width / 2.0, building.rect.y + building.rect.height / 2.0, z1),
                top_ring[index],
                top_ring[next_index],
            ],
            roof_color,
            tag,
        )
    if edges:
        edges.add_loop([(x, y, z1 + 0.012) for x, y, _ in top_ring])
        edges.add_loop([(x, y, z0 + 0.008) for x, y, _ in bottom])
        edges.add_vertical_edges(top_ring, z0, z1 + 0.012)


def add_building(
    mesh: MeshData,
    building: Building,
    wall_color: str,
    roof_color: str,
    edges: EdgeData | None = None,
    tag: int = -1,
) -> None:
    shape = building.shape
    if shape == STEPPED:
        _add_stepped(mesh, edges, building, wall_color, roof_color, tag)
    elif shape == BUNKER:
        _add_bunker(mesh, edges, building, wall_color, roof_color, tag)
    elif shape == HEX_TOWER:
        _add_prism(mesh, edges, building, wall_color, roof_color, tag, 6)
    elif shape == OCTAGON_TOWER:
        _add_prism(mesh, edges, building, wall_color, roof_color, tag, 8)
    else:
        _add_classic(mesh, edges, building, wall_color, roof_color, tag)


def build_platform_mesh(layout: Layout) -> MeshData:
    mesh = MeshData()
    for district in layout.districts:
        add_cuboid(
            mesh,
            district.platform,
            district.z0,
            district.z0 + district.height,
            platform_side_color(district.level),
            platform_top_color(district.level),
        )
    return mesh


def build_ground_mesh(bounds: Rect) -> MeshData:
    mesh = MeshData()
    margin = max(8.0, bounds.width * 0.08)
    x0 = bounds.x - margin
    y0 = bounds.y - margin
    x1 = bounds.right + margin
    y1 = bounds.top + margin
    mesh.add_quad(
        [(x0, y0, -0.08), (x1, y0, -0.08), (x1, y1, -0.08), (x0, y1, -0.08)],
        ground_color(),
    )
    return mesh


def build_grid_segments(
    bounds: Rect,
    steps: int = 10,
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    xs: list[float | None] = []
    ys: list[float | None] = []
    zs: list[float | None] = []
    margin = max(8.0, bounds.width * 0.08)
    x0 = bounds.x - margin
    y0 = bounds.y - margin
    x1 = bounds.right + margin
    y1 = bounds.top + margin
    for index in range(steps + 1):
        fraction = index / steps
        x = x0 + (x1 - x0) * fraction
        y = y0 + (y1 - y0) * fraction
        xs.extend((x, x, None))
        ys.extend((y0, y1, None))
        zs.extend((-0.06, -0.06, None))
        xs.extend((x0, x1, None))
        ys.extend((y, y, None))
        zs.extend((-0.06, -0.06, None))
    return xs, ys, zs


def build_platform_edges(layout: Layout) -> dict[int, EdgeData]:
    by_level: dict[int, EdgeData] = {}
    for district in layout.districts:
        edges = by_level.setdefault(district.level, EdgeData())
        top = district.z0 + district.height
        edges.add_loop(_rect_points(district.platform, top + 0.022))
        edges.add_loop(_rect_points(district.platform, district.z0 + 0.01))
        corners = _rect_points(district.platform, district.z0)
        edges.add_vertical_edges(corners, district.z0, top + 0.022)
    return by_level


def build_district_labels(layout: Layout) -> list[DistrictLabel]:
    labels: list[DistrictLabel] = []
    for district in layout.districts:
        x_factor = 0.5 if district.level == 1 else (0.28 if district.level == 2 else 0.72)
        labels.append(
            DistrictLabel(
                x=district.platform.x + district.platform.width * x_factor,
                y=district.platform.y - 0.55,
                z=district.z0
                + district.height
                + 1.15
                + (district.level - 1) * 0.85,
                text=district.label,
                level=district.level,
            )
        )
    return labels
