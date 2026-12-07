from __future__ import annotations

from typing import Protocol

from reposcape.config import Config
from reposcape.models import RepoSnapshot


class Source(Protocol):
    def load(self, config: Config) -> RepoSnapshot: ...
