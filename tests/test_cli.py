from __future__ import annotations

import json
import re
from pathlib import Path

from reposcape.cli import main


def test_cli_builds_html_from_local_folder(tmp_path: Path) -> None:
    source = tmp_path / "sample"
    (source / "src").mkdir(parents=True)
    (source / "src" / "app.py").write_text(
        "print('hello')\nprint('world')\n",
        encoding="utf-8",
    )
    (source / "README.md").write_text("# Demo\n", encoding="utf-8")
    output = tmp_path / "city.html"

    exit_code = main(
        [
            str(source),
            "-o",
            str(output),
            "--quiet",
        ]
    )

    assert exit_code == 0
    assert output.exists()
    page = output.read_text(encoding="utf-8")
    assert "<html" in page
    assert "reposcape" in page
    assert "Plotly.newPlot" in page
    assert "drag to orbit" in page
    assert 'id="city-search"' in page
    assert 'id="file-panel"' in page
    assert "fileFromPick" in page
    assert "glplot.selection" in page
    assert "vscode://file/" in page

    match = re.search(
        r'<script id="reposcape-data" type="application/json">(.*?)</script>',
        page,
        re.DOTALL,
    )
    assert match is not None
    payload = json.loads(match.group(1))
    assert payload["sourceKind"] == "local"
    assert len(payload["files"]) == 2
    app = next(item for item in payload["files"] if item["path"] == "src/app.py")
    assert app["snippet"] == "print('hello')\nprint('world')"
    assert app["vscodeUrl"].startswith("vscode://file/")


def test_cli_reports_missing_source() -> None:
    exit_code = main(["definitely-not-a-real-source", "--quiet"])
    assert exit_code == 2
