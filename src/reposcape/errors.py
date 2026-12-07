from __future__ import annotations


class RepoScapeError(Exception):
    exit_code = 1


class UsageError(RepoScapeError):
    exit_code = 2


class SourceError(RepoScapeError):
    exit_code = 3


class RateLimitError(SourceError):
    def __init__(self, message: str, reset_epoch: int | None = None) -> None:
        super().__init__(message)
        self.reset_epoch = reset_epoch


class DataError(RepoScapeError):
    exit_code = 4


class RenderError(RepoScapeError):
    exit_code = 5
