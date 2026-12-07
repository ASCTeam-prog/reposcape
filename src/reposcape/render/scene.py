from __future__ import annotations

import html
import math
from collections import defaultdict

import plotly.graph_objects as go

from reposcape.config import Config
from reposcape.models import Building, Layout
from reposcape.render.geometry import (
    EdgeData,
    MeshData,
    add_building,
    build_district_labels,
    build_ground_mesh,
    build_grid_segments,
    build_platform_edges,
    build_platform_mesh,
)
from reposcape.render.palette import (
    BACKGROUND,
    platform_edge_color,
    rgba,
    roof_for,
    wall_for,
)


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024.0 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{value:.1f} GB"


def _display_languages(layout: Layout, top_count: int) -> tuple[dict[str, str], dict[str, int]]:
    ordered = sorted(
        layout.language_totals.items(),
        key=lambda pair: (-pair[1], pair[0]),
    )
    top = {language for language, _ in ordered[:top_count]}
    display_for = {
        language: language if language in top else "Other"
        for language in layout.language_totals
    }
    totals: dict[str, int] = defaultdict(int)
    for language, total in layout.language_totals.items():
        totals[display_for[language]] += total
    return display_for, dict(totals)


def _mesh_trace(
    mesh: MeshData,
    *,
    name: str,
    accent: str,
    showlegend: bool,
) -> go.Mesh3d:
    trace_kwargs = {
        "x": mesh.vertices[0::3],
        "y": mesh.vertices[1::3],
        "z": mesh.vertices[2::3],
        "i": mesh.i,
        "j": mesh.j,
        "k": mesh.k,
        "color": accent,
        "vertexcolor": mesh.colors,
        "flatshading": True,
        "lighting": dict(
            ambient=0.88,
            diffuse=0.3,
            specular=0.1,
            roughness=0.5,
            fresnel=0.08,
        ),
        "lightposition": dict(x=-180.0, y=-260.0, z=320.0),
        "name": name,
        "legendgroup": name,
        "showlegend": showlegend,
        "hoverinfo": "skip",
        "opacity": 1.0,
    }
    if mesh.tags:
        trace_kwargs["customdata"] = mesh.tags
    return go.Mesh3d(**trace_kwargs)


def _hover_levels(height: float) -> tuple[float, ...]:
    if height <= 1.2:
        return (0.35, 0.82)
    count = max(3, min(7, 2 + int(math.ceil(height / 3.5))))
    return tuple((index + 0.5) / count for index in range(count))


def _add_line_glow(
    figure: go.Figure,
    edges: EdgeData,
    *,
    color: str,
    name: str,
    width: float = 1.1,
    glow_width: float = 4.0,
) -> None:
    if edges.is_empty:
        return
    figure.add_trace(
        go.Scatter3d(
            x=edges.xs,
            y=edges.ys,
            z=edges.zs,
            mode="lines",
            line=dict(color=rgba(color, 0.14), width=glow_width),
            hoverinfo="skip",
            showlegend=False,
            name=f"{name} glow",
        )
    )
    figure.add_trace(
        go.Scatter3d(
            x=edges.xs,
            y=edges.ys,
            z=edges.zs,
            mode="lines",
            line=dict(color=rgba(color, 0.9), width=width),
            hoverinfo="skip",
            showlegend=False,
            name=name,
        )
    )


def build_figure(layout: Layout, config: Config) -> go.Figure:
    figure = go.Figure()
    display_for, display_totals = _display_languages(layout, config.top_languages)

    ground = build_ground_mesh(layout.bounds)
    figure.add_trace(_mesh_trace(ground, name="ground", accent=BACKGROUND, showlegend=False))

    grid_x, grid_y, grid_z = build_grid_segments(layout.bounds)
    figure.add_trace(
        go.Scatter3d(
            x=grid_x,
            y=grid_y,
            z=grid_z,
            mode="lines",
            line=dict(color="rgba(0, 240, 255, 0.2)", width=1),
            hoverinfo="skip",
            showlegend=False,
            name="street grid",
        )
    )

    platforms = build_platform_mesh(layout)
    figure.add_trace(
        _mesh_trace(
            platforms,
            name="districts",
            accent="#0a1a2f",
            showlegend=False,
        )
    )

    for level, edges in sorted(build_platform_edges(layout).items()):
        _add_line_glow(
            figure,
            edges,
            color=platform_edge_color(level),
            name=f"district boundaries level {level}",
            width=1.7,
            glow_width=5.0,
        )

    meshes: dict[str, MeshData] = {}
    edge_meshes: dict[str, EdgeData] = {}
    for index, building in enumerate(layout.buildings):
        display_language = display_for.get(building.language, "Other")
        mesh = meshes.setdefault(display_language, MeshData())
        edges = edge_meshes.setdefault(display_language, EdgeData())
        add_building(
            mesh,
            building,
            wall_for(display_language),
            roof_for(display_language),
            edges=edges,
            tag=index,
        )

    languages = sorted(
        meshes,
        key=lambda language: (-display_totals.get(language, 0), language),
    )
    for language in languages:
        mesh = meshes[language]
        if mesh.is_empty:
            continue
        figure.add_trace(
            _mesh_trace(
                mesh,
                name=language,
                accent=roof_for(language),
                showlegend=True,
            )
        )
        _add_line_glow(
            figure,
            edge_meshes[language],
            color=roof_for(language),
            name=f"{language} building outlines",
            width=1.15,
            glow_width=3.2,
        )

    hover_x: list[float] = []
    hover_y: list[float] = []
    hover_z: list[float] = []
    hover_colors: list[str] = []
    customdata: list[list[str | int]] = []
    for index, building in enumerate(layout.buildings):
        display_language = display_for.get(building.language, "Other")
        loc_text = f"{building.loc:,}"
        if building.loc_estimated:
            loc_text += " (estimated)"
        levels = _hover_levels(building.height)
        for fraction in levels:
            hover_x.append(building.rect.x + building.rect.width / 2.0)
            hover_y.append(building.rect.y - 0.03)
            hover_z.append(building.z0 + building.height * fraction)
            hover_colors.append(roof_for(display_language))
            customdata.append(
                [
                    html.escape(building.path),
                    html.escape(building.district),
                    html.escape(building.language),
                    loc_text,
                    _human_size(building.size),
                    f"{building.loc_share:.2f}%",
                    index,
                ]
            )

    figure.add_trace(
        go.Scatter3d(
            x=hover_x,
            y=hover_y,
            z=hover_z,
            mode="markers",
            marker=dict(
                size=3.3,
                color=hover_colors,
                opacity=0.92,
                line=dict(width=0),
            ),
            customdata=customdata,
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "<span style='color:#00f0ff'>district</span> %{customdata[1]}<br>"
                "<span style='color:#00f0ff'>language</span> %{customdata[2]}<br>"
                "<span style='color:#00f0ff'>LOC</span> %{customdata[3]}<br>"
                "<span style='color:#00f0ff'>size</span> %{customdata[4]}<br>"
                "<span style='color:#00f0ff'>share</span> %{customdata[5]}"
                "<extra></extra>"
            ),
            showlegend=False,
            name="floor beacons",
        )
    )

    figure.add_trace(
        go.Scatter3d(
            x=[],
            y=[],
            z=[],
            mode="lines+markers",
            line=dict(color="#ff2bd6", width=3),
            marker=dict(
                size=9,
                color="#00f0ff",
                symbol="circle-open",
                line=dict(color="#ff2bd6", width=4),
            ),
            hoverinfo="skip",
            showlegend=False,
            name="search beacon",
        )
    )

    district_annotations = []
    for label in build_district_labels(layout):
        accent = platform_edge_color(label.level)
        district_annotations.append(
            dict(
                x=label.x,
                y=label.y,
                z=label.z,
                text=f"<b>{html.escape(label.text)}</b>",
                showarrow=False,
                font=dict(
                    size=15 if label.level == 1 else 13,
                    color="#f4feff",
                    family="Rajdhani, Segoe UI, Inter, sans-serif",
                ),
                bgcolor="rgba(5, 8, 18, 0.94)",
                bordercolor=accent,
                borderwidth=1,
                borderpad=5,
                opacity=0.98,
                align="center",
                yshift=-4 + (label.level - 1) * 28,
            )
        )

    loc_mode = "estimated LOC" if layout.loc_mode == "estimate" else "exact LOC"
    subtitle = (
        f"{len(layout.buildings):,} buildings  ·  {layout.total_loc:,} LOC"
        f"  ·  {len(layout.language_totals):,} languages"
        f"  ·  {len(layout.districts):,} districts  ·  {loc_mode}"
    )
    title = f"<b>REPOSCAPE</b>  //  {html.escape(layout.repo_label)}"

    figure.add_annotation(
        xref="paper",
        yref="paper",
        x=0.015,
        y=0.975,
        xanchor="left",
        yanchor="top",
        text=title,
        showarrow=False,
        font=dict(size=24, color="#e5feff", family="Rajdhani, Segoe UI, Inter, sans-serif"),
        align="left",
    )
    figure.add_annotation(
        xref="paper",
        yref="paper",
        x=0.015,
        y=0.938,
        xanchor="left",
        yanchor="top",
        text=subtitle,
        showarrow=False,
        font=dict(size=12, color="#00f0ff", family="Cascadia Code, Consolas, monospace"),
        align="left",
    )
    figure.add_annotation(
        xref="paper",
        yref="paper",
        x=0.015,
        y=0.025,
        xanchor="left",
        yanchor="bottom",
        text=(
            "click any tower to inspect  ·  / to search  ·  drag to orbit"
            "  ·  double-click a legend entry to isolate a language"
        ),
        showarrow=False,
        font=dict(size=11, color="rgba(190, 245, 255, 0.62)"),
        align="left",
    )
    if layout.warnings:
        warning = layout.warnings[0]
        if len(warning) > 150:
            warning = warning[:147].rstrip() + "..."
        figure.add_annotation(
            xref="paper",
            yref="paper",
            x=0.015,
            y=0.060,
            xanchor="left",
            yanchor="bottom",
            text=f"{len(layout.warnings)} warning(s): {html.escape(warning)}",
            showarrow=False,
            font=dict(size=10, color="#ffb000"),
            bgcolor="rgba(24, 12, 4, 0.82)",
            bordercolor="rgba(255, 176, 0, 0.45)",
            borderwidth=1,
            borderpad=5,
            align="left",
        )

    figure.update_layout(
        paper_bgcolor=BACKGROUND,
        plot_bgcolor=BACKGROUND,
        margin=dict(l=0, r=0, t=0, b=0),
        showlegend=True,
        hovermode="closest",
        hoverlabel=dict(
            bgcolor="#050b17",
            bordercolor="#00f0ff",
            font=dict(
                color="#e5feff",
                size=12,
                family="Cascadia Code, Consolas, monospace",
            ),
            align="left",
        ),
        legend=dict(
            x=0.985,
            xanchor="right",
            y=0.975,
            yanchor="top",
            bgcolor="rgba(4, 8, 20, 0.88)",
            bordercolor="rgba(0, 240, 255, 0.4)",
            borderwidth=1,
            font=dict(color="#bdfaff", size=11, family="Cascadia Code, Consolas, monospace"),
            title=dict(
                text="LANGUAGES",
                font=dict(color="#00f0ff", size=11),
            ),
            itemsizing="constant",
        ),
        scene=dict(
            bgcolor=BACKGROUND,
            dragmode="orbit",
            aspectmode="manual",
            aspectratio=dict(x=1.0, y=1.0, z=0.68),
            camera=dict(
                eye=dict(x=1.02, y=-1.22, z=0.8),
                center=dict(x=0.0, y=0.0, z=0.02),
                up=dict(x=0.0, y=0.0, z=1.0),
                projection=dict(type="perspective"),
            ),
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
            zaxis=dict(visible=False),
            annotations=district_annotations,
        ),
        uirevision="reposcape",
        font=dict(
            family="Segoe UI, Inter, sans-serif",
            color="#e5feff",
        ),
    )
    return figure
