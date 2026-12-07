from __future__ import annotations

from reposcape.analysis.filtering import (
    limit_snapshot_files,
    should_prune_directory,
    skip_reason,
)
from reposcape.config import Config
from reposcape.models import FileRecord, RepoSnapshot


def test_skip_reason_covers_common_noise() -> None:
    config = Config(source=".")
    assert skip_reason("node_modules/react/index.js", 100, config) == "ignored directory"
    assert skip_reason("src/reposcape.egg-info/PKG-INFO", 100, config) == "ignored directory"
    assert skip_reason("src/logo.png", 100, config) == "binary extension"
    assert skip_reason("package-lock.json", 100, config) == "generated file"
    assert skip_reason("src/app.js", 100, config) is None


def test_skip_reason_respects_size_and_patterns() -> None:
    config = Config(
        source=".",
        max_file_mb=0.001,
        excludes=("generated/*",),
        includes=("src/*", "README.md"),
    )
    assert skip_reason("src/app.py", 10, config) is None
    assert skip_reason("src/app.py", 10_000, config) == "file too large"
    assert skip_reason("README.md", 10, config) is None
    assert skip_reason("docs/guide.md", 10, config) == "not included"


def test_user_exclude_pattern() -> None:
    config = Config(source=".", excludes=("*.test.js", "scratch/*"))
    assert skip_reason("src/app.test.js", 10, config) == "excluded by user"
    assert skip_reason("scratch/note.txt", 10, config) == "excluded by user"
    assert skip_reason("src/app.js", 10, config) is None


def test_directory_pruning() -> None:
    config = Config(source=".", excludes=("legacy/*",))
    assert should_prune_directory("node_modules/pkg", config)
    assert should_prune_directory(".venv", config)
    assert should_prune_directory("src/reposcape.egg-info", config)
    assert should_prune_directory("legacy/old", config)
    assert not should_prune_directory("src", config)


def test_file_limit_keeps_largest_by_loc() -> None:
    snapshot = RepoSnapshot(
        label="demo",
        kind="local",
        files=[
            FileRecord("small.py", 100, "Python", 5),
            FileRecord("large.py", 500, "Python", 50),
            FileRecord("medium.py", 300, "Python", 25),
        ],
    )
    limit_snapshot_files(snapshot, 2)
    assert [file.path for file in snapshot.files] == ["large.py", "medium.py"]
    assert any(item.reason == "file limit" for item in snapshot.skipped)
    assert snapshot.warnings
