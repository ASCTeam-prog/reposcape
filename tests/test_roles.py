from __future__ import annotations

from reposcape.analysis.roles import (
    BUNKER,
    CLASSIC,
    HEX_TOWER,
    OCTAGON_TOWER,
    STEPPED,
    shape_for_file,
)


def test_large_code_file_becomes_stepped_tower() -> None:
    assert shape_for_file("src/engine.py", "Python", 151) == STEPPED
    assert shape_for_file("src/engine.py", "Python", 150) == CLASSIC


def test_test_files_become_hexagonal_towers() -> None:
    assert shape_for_file("tests/test_engine.py", "Python", 500) == HEX_TOWER
    assert shape_for_file("src/engine_test.py", "Python", 500) == HEX_TOWER
    assert shape_for_file("src/App.test.tsx", "TypeScript", 500) == HEX_TOWER


def test_interface_modules_become_octagonal_towers() -> None:
    assert shape_for_file("src/components/Button.tsx", "TypeScript", 80) == OCTAGON_TOWER
    assert shape_for_file("src/ui/panel.py", "Python", 80) == OCTAGON_TOWER


def test_configs_and_docs_become_bunkers() -> None:
    assert shape_for_file("package.json", "JSON", 500) == BUNKER
    assert shape_for_file("config/app.yaml", "YAML", 500) == BUNKER
    assert shape_for_file("pyproject.toml", "TOML", 500) == BUNKER
    assert shape_for_file("docs/README.md", "Markdown", 500) == BUNKER
    assert shape_for_file("LICENSE", "Other", 20) == BUNKER
