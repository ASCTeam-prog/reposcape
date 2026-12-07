from __future__ import annotations

from pathlib import Path, PurePosixPath
from urllib.parse import quote

from reposcape.config import Config
from reposcape.models import Layout, RepoSnapshot
from reposcape.sources.github import parse_github_url


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024.0 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{value:.1f} GB"


def _github_file_url(
    config: Config,
    snapshot: RepoSnapshot,
    path: str,
) -> str | None:
    parsed = parse_github_url(config.source)
    if parsed is None:
        return None
    ref = snapshot.ref or parsed.ref or "main"
    encoded_ref = quote(ref, safe="/")
    encoded_path = quote(path, safe="/")
    return (
        f"https://github.com/{quote(parsed.owner)}/{quote(parsed.repo)}"
        f"/blob/{encoded_ref}/{encoded_path}"
    )


def _vscode_url(root: Path, path: str) -> str | None:
    try:
        absolute = (root / Path(*PurePosixPath(path).parts)).resolve()
    except (OSError, ValueError):
        return None
    if not absolute.is_relative_to(root):
        return None
    return "vscode://file/" + quote(absolute.as_posix(), safe="/:")


def build_city_payload(
    layout: Layout,
    snapshot: RepoSnapshot,
    config: Config,
) -> dict:
    files_by_path = {file.path: file for file in snapshot.files}
    root_value = snapshot.meta.get("path")
    local_root = (
        Path(str(root_value)).resolve()
        if layout.source_kind == "local" and root_value
        else None
    )
    files = []
    for index, building in enumerate(layout.buildings):
        file = files_by_path.get(building.path)
        snippet = file.snippet if file is not None else ""
        github_url = (
            _github_file_url(config, snapshot, building.path)
            if layout.source_kind == "github"
            else None
        )
        vscode_url = (
            _vscode_url(local_root, building.path)
            if local_root is not None
            else None
        )
        files.append(
            {
                "index": index,
                "path": building.path,
                "name": PurePosixPath(building.path).name,
                "district": building.district,
                "language": building.language,
                "loc": building.loc,
                "locEstimated": building.loc_estimated,
                "locShare": round(building.loc_share, 4),
                "size": building.size,
                "sizeLabel": _human_size(building.size),
                "shape": building.shape,
                "snippet": snippet,
                "githubUrl": github_url,
                "vscodeUrl": vscode_url,
                "x": building.rect.x + building.rect.width / 2.0,
                "y": building.rect.y + building.rect.height / 2.0,
                "z": building.z0 + building.height,
            }
        )

    return {
        "repo": layout.repo_label,
        "sourceKind": layout.source_kind,
        "ref": snapshot.ref,
        "totalLoc": layout.total_loc,
        "totalSize": layout.total_size,
        "locMode": layout.loc_mode,
        "districtDepth": layout.district_depth,
        "bounds": {
            "x": layout.bounds.x,
            "y": layout.bounds.y,
            "width": layout.bounds.width,
            "height": layout.bounds.height,
        },
        "files": files,
    }
