from __future__ import annotations

from reposcape.analysis.roles import BUNKER, CLASSIC, HEX_TOWER, OCTAGON_TOWER, STEPPED
from reposcape.config import Config
from reposcape.layout.squarify import layout_city
from reposcape.models import FileRecord, RepoSnapshot
from reposcape.render.scene import build_figure


def make_layout():
    files = [
        FileRecord("README.md", 500, "Markdown", 40),
        FileRecord("src/small.py", 200, "Python", 25),
        FileRecord("src/core/engine.py", 8000, "Python", 400),
        FileRecord("src/ui/app.tsx", 1200, "TypeScript", 90),
        FileRecord("tests/test_engine.py", 900, "Python", 110),
    ]
    snapshot = RepoSnapshot(
        label="demo",
        kind="local",
        files=files,
        loc_mode="exact",
    )
    return layout_city(snapshot, Config(source="demo"))


def test_scene_uses_neon_lighting_and_rich_geometry() -> None:
    layout = make_layout()
    figure = build_figure(layout, Config(source="demo"))

    assert {building.shape for building in layout.buildings} == {
        BUNKER,
        CLASSIC,
        STEPPED,
        OCTAGON_TOWER,
        HEX_TOWER,
    }

    meshes = [trace for trace in figure.data if trace.type == "mesh3d"]
    language_meshes = [trace for trace in meshes if trace.showlegend]
    assert language_meshes
    for trace in language_meshes:
        assert trace.lighting.ambient == 0.88
        assert trace.lighting.diffuse == 0.3
        assert trace.lighting.specular == 0.1
        assert trace.customdata is not None
        assert len(trace.customdata) == len(trace.x)

    hover = next(trace for trace in figure.data if trace.name == "floor beacons")
    assert len(hover.x) > len(layout.buildings)
    assert "%{customdata[0]}" in hover.hovertemplate

    assert any(trace.name == "search beacon" for trace in figure.data)
    assert any("building outlines" in (trace.name or "") for trace in figure.data)
    assert any("district boundaries" in (trace.name or "") for trace in figure.data)


def test_scene_annotations_label_every_platform() -> None:
    layout = make_layout()
    figure = build_figure(layout, Config(source="demo"))
    annotations = list(figure.layout.scene.annotations)

    assert len(annotations) == len(layout.districts)
    assert {annotation.text for annotation in annotations} == {
        f"<b>{district.label}</b>" for district in layout.districts
    }
    for annotation in annotations:
        assert annotation.font.size >= 13
        assert annotation.bgcolor.startswith("rgba(")
        assert annotation.bordercolor
