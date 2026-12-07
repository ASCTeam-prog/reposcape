from __future__ import annotations

import os
from pathlib import Path

from reposcape.analysis.filtering import (
    normalize_path,
    should_prune_directory,
    skip_reason,
)
from reposcape.analysis.languages import detect_language
from reposcape.analysis.loc import count_loc_bytes, extract_snippet
from reposcape.config import Config
from reposcape.errors import SourceError
from reposcape.models import FileRecord, RepoSnapshot, SkippedFile


class LocalSource:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def load(self, config: Config) -> RepoSnapshot:
        if not self.root.exists():
            raise SourceError(f"Local path does not exist: {self.root}")
        if not self.root.is_dir():
            raise SourceError(f"Local source is not a directory: {self.root}")

        snapshot = RepoSnapshot(
            label=self.root.name or str(self.root),
            kind="local",
            loc_mode="exact",
            meta={"path": str(self.root)},
        )
        root_text = str(self.root)

        for current_root, dirnames, filenames in os.walk(
            self.root, followlinks=False
        ):
            relative_dir = os.path.relpath(current_root, root_text)
            relative_dir = "" if relative_dir == "." else normalize_path(relative_dir)

            dirnames[:] = sorted(
                dirname
                for dirname in dirnames
                if not should_prune_directory(
                    f"{relative_dir}/{dirname}".strip("/"), config
                )
                and not os.path.islink(os.path.join(current_root, dirname))
            )

            for filename in sorted(filenames):
                full_path = Path(current_root, filename)
                relative_path = (
                    f"{relative_dir}/{filename}" if relative_dir else filename
                )
                relative_path = normalize_path(relative_path)
                snapshot.total_seen += 1

                if full_path.is_symlink():
                    snapshot.skipped.append(SkippedFile(relative_path, "symlink"))
                    continue

                try:
                    size = full_path.stat().st_size
                except OSError as exc:
                    snapshot.skipped.append(
                        SkippedFile(relative_path, f"stat failed: {exc}")
                    )
                    continue

                reason = skip_reason(relative_path, size, config)
                if reason:
                    snapshot.skipped.append(SkippedFile(relative_path, reason))
                    continue

                try:
                    with full_path.open("rb") as handle:
                        data = handle.read(config.max_file_bytes + 1)
                except OSError as exc:
                    snapshot.skipped.append(
                        SkippedFile(relative_path, f"read failed: {exc}")
                    )
                    continue

                if len(data) > config.max_file_bytes:
                    snapshot.skipped.append(
                        SkippedFile(relative_path, "file too large")
                    )
                    continue

                loc = count_loc_bytes(data)
                if loc is None:
                    snapshot.skipped.append(
                        SkippedFile(relative_path, "binary content")
                    )
                    continue

                snapshot.files.append(
                    FileRecord(
                        path=relative_path,
                        size=size,
                        language=detect_language(relative_path),
                        loc=loc,
                        loc_estimated=False,
                        snippet=extract_snippet(data),
                    )
                )

        snapshot.files.sort(key=lambda file: file.path)
        return snapshot
