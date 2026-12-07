from __future__ import annotations

from reposcape.config import Config
from reposcape.layout.squarify import layout_city
from reposcape.models import FileRecord, RepoSnapshot
from reposcape.render.payload import build_city_payload


def test_payload_links_github_files_and_embeds_snippets() -> None:
    snapshot = RepoSnapshot(
        label="acme/demo",
        kind="github",
        ref="main",
        files=[
            FileRecord(
                "src/app.py",
                300,
                "Python",
                20,
                snippet="print('demo')\n",
            )
        ],
        loc_mode="exact",
    )
    config = Config(source="https://github.com/acme/demo", district_depth=1)
    layout = layout_city(snapshot, config)
    payload = build_city_payload(layout, snapshot, config)

    file = payload["files"][0]
    assert file["snippet"] == "print('demo')\n"
    assert file["githubUrl"] == "https://github.com/acme/demo/blob/main/src/app.py"
    assert file["vscodeUrl"] is None
    assert file["x"] > 0
    assert file["z"] > 0


def test_payload_links_local_files_to_vscode(tmp_path) -> None:
    source = tmp_path / "project"
    source.mkdir()
    (source / "main.py").write_text("print('x')\n", encoding="utf-8")
    snapshot = RepoSnapshot(
        label="project",
        kind="local",
        files=[
            FileRecord(
                "main.py",
                10,
                "Python",
                1,
                snippet="print('x')",
            )
        ],
        meta={"path": str(source)},
        loc_mode="exact",
    )
    config = Config(source=str(source), district_depth=1)
    layout = layout_city(snapshot, config)
    payload = build_city_payload(layout, snapshot, config)

    file = payload["files"][0]
    assert file["githubUrl"] is None
    assert file["vscodeUrl"].startswith("vscode://file/")
    assert file["vscodeUrl"].replace("%20", " ").endswith("project/main.py")
