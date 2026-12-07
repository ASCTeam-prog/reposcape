from __future__ import annotations

import time

from reposcape.config import Config
from reposcape.layout.squarify import layout_city
from reposcape.models import FileRecord, RepoSnapshot


def test_layout_scales_to_ten_thousand_files() -> None:
    files = [
        FileRecord(
            path=f"package_{index % 20}/module_{index % 50}/file_{index}.py",
            size=50 + (index * 37) % 5000,
            language="Python",
            loc=1 + (index * 13) % 300,
        )
        for index in range(10_000)
    ]
    snapshot = RepoSnapshot(
        label="benchmark",
        kind="local",
        files=files,
        loc_mode="exact",
    )

    started = time.perf_counter()
    layout = layout_city(
        snapshot,
        Config(source="benchmark", max_files=10_000, district_depth=1),
    )
    elapsed = time.perf_counter() - started

    assert len(layout.buildings) == 10_000
    assert len(layout.districts) == 20
    assert elapsed < 15.0
