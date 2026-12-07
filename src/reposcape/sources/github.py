from __future__ import annotations

import re
import tarfile
import time
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote, unquote, urlparse

import requests

from reposcape.analysis.filtering import normalize_path, skip_reason
from reposcape.analysis.languages import detect_language
from reposcape.analysis.loc import count_loc_bytes, estimate_loc, extract_snippet
from reposcape.config import Config
from reposcape.errors import RateLimitError, SourceError
from reposcape.models import FileRecord, RepoSnapshot, SkippedFile

API_ROOT = "https://api.github.com"
CODELOAD_ROOT = "https://codeload.github.com"
OWNER_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
RETRY_STATUS = {500, 502, 503, 504}
MAX_ATTEMPTS = 3


@dataclass(frozen=True, slots=True)
class GitHubRef:
    owner: str
    repo: str
    ref: str | None = None
    subpath: str | None = None

    @property
    def slug(self) -> str:
        base = f"{self.owner}/{self.repo}"
        if self.subpath:
            return f"{base}/{self.subpath}"
        return base


def parse_github_url(url: str) -> GitHubRef | None:
    value = url.strip()
    if not value:
        return None

    if value.startswith("git@github.com:"):
        value = "https://github.com/" + value.split(":", 1)[1]
    elif not value.lower().startswith(("http://", "https://")):
        if value.lower().startswith(("github.com/", "www.github.com/")):
            value = "https://" + value

    parsed = urlparse(value)
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host != "github.com":
        return None

    segments = [unquote(part) for part in parsed.path.split("/") if part]
    if len(segments) < 2:
        return None

    owner, repo = segments[0], segments[1]
    if repo.lower().endswith(".git"):
        repo = repo[:-4]
    if not OWNER_REPO_RE.fullmatch(owner) or not OWNER_REPO_RE.fullmatch(repo):
        return None
    if repo in {".", ".."}:
        return None

    ref: str | None = None
    subpath: str | None = None
    if len(segments) >= 4 and segments[2] in {"tree", "blob"}:
        ref = segments[3] or None
        if len(segments) > 4:
            subpath = normalize_path("/".join(segments[4:])) or None

    return GitHubRef(owner=owner, repo=repo, ref=ref, subpath=subpath)


class GitHubClient:
    def __init__(self, token: str | None = None) -> None:
        self.token = token
        self.api_calls = 0
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "reposcape/0.1.0",
            }
        )
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def close(self) -> None:
        self.session.close()

    def _rate_limit_error(self, response: requests.Response) -> RateLimitError:
        reset_header = response.headers.get("X-RateLimit-Reset")
        reset_epoch = int(reset_header) if reset_header and reset_header.isdigit() else None
        message = (
            "GitHub REST API rate limit exhausted. Set GITHUB_TOKEN to raise "
            "the limit from 60 to 5000 requests per hour, or use a local clone."
        )
        if reset_epoch:
            message += f" The limit resets at epoch {reset_epoch}."
        return RateLimitError(message, reset_epoch=reset_epoch)

    def request(
        self,
        url: str,
        *,
        stream: bool = False,
        api: bool = False,
    ) -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(MAX_ATTEMPTS):
            if api:
                self.api_calls += 1
            try:
                response = self.session.get(
                    url,
                    timeout=(5, 40),
                    stream=stream,
                    allow_redirects=True,
                )
            except requests.RequestException as exc:
                last_error = exc
                if attempt < MAX_ATTEMPTS - 1:
                    time.sleep(0.5 * (2**attempt))
                    continue
                raise SourceError(f"Network error while contacting GitHub: {exc}") from exc

            if response.status_code in RETRY_STATUS and attempt < MAX_ATTEMPTS - 1:
                response.close()
                time.sleep(0.5 * (2**attempt))
                continue

            if response.status_code in {403, 429}:
                remaining = response.headers.get("X-RateLimit-Remaining")
                retry_after = response.headers.get("Retry-After")
                text = response.text[:500].lower()
                if response.status_code == 429 or remaining == "0" or "secondary rate" in text:
                    response.close()
                    if retry_after and retry_after.isdigit():
                        raise RateLimitError(
                            "GitHub temporarily throttled the request. "
                            "Wait before retrying or set GITHUB_TOKEN.",
                            reset_epoch=int(time.time()) + int(retry_after),
                        ) from None
                    raise self._rate_limit_error(response) from None
                response.close()
                raise SourceError(
                    "GitHub denied access. The repository may be private or blocked."
                )

            if response.status_code == 404:
                response.close()
                raise SourceError(
                    "GitHub repository, ref, or path not found. Private repositories "
                    "are not supported without a token."
                )

            if response.status_code == 409:
                response.close()
                raise SourceError("GitHub repository is empty.")

            if response.status_code == 451:
                response.close()
                raise SourceError("GitHub repository is unavailable for legal reasons.")

            if response.status_code >= 400:
                body = response.text[:300].replace("\n", " ")
                response.close()
                raise SourceError(
                    f"GitHub request failed with HTTP {response.status_code}: {body}"
                )

            return response

        raise SourceError(f"GitHub request failed: {last_error}")

    def get_json(self, path: str) -> dict[str, Any]:
        response = self.request(API_ROOT + path, api=True)
        try:
            payload = response.json()
        except ValueError as exc:
            raise SourceError("GitHub returned an invalid JSON response.") from exc
        finally:
            response.close()
        if not isinstance(payload, dict):
            raise SourceError("GitHub returned an unexpected response shape.")
        return payload

    def metadata(self, owner: str, repo: str) -> dict[str, Any]:
        return self.get_json(f"/repos/{quote(owner)}/{quote(repo)}")

    def tree(self, owner: str, repo: str, ref: str) -> dict[str, Any]:
        encoded_ref = quote(ref, safe="")
        return self.get_json(
            f"/repos/{quote(owner)}/{quote(repo)}/git/trees/{encoded_ref}?recursive=1"
        )

    def archive(self, owner: str, repo: str, ref: str) -> requests.Response:
        url = f"{CODELOAD_ROOT}/{quote(owner)}/{quote(repo)}/tar.gz/{quote(ref, safe='')}"
        return self.request(url, stream=True, api=False)


def _within_subpath(path: str, subpath: str | None) -> bool:
    if not subpath:
        return True
    normalized = normalize_path(path)
    return normalized == subpath or normalized.startswith(subpath + "/")


def _tree_entries(
    tree_payload: dict[str, Any],
    ref: GitHubRef,
    config: Config,
) -> list[dict[str, Any]]:
    entries = tree_payload.get("tree", [])
    if not isinstance(entries, list):
        raise SourceError("GitHub tree response has no file list.")
    result: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("type") != "blob":
            continue
        path = normalize_path(str(entry.get("path", "")))
        if not path or not _within_subpath(path, ref.subpath):
            continue
        result.append({**entry, "path": path})
    return result


def _snapshot_from_tree(
    ref: GitHubRef,
    config: Config,
    tree_payload: dict[str, Any],
    metadata: dict[str, Any],
    api_calls: int,
) -> RepoSnapshot:
    snapshot = RepoSnapshot(
        label=ref.slug,
        kind="github",
        ref=ref.ref,
        loc_mode="estimate",
        meta=metadata,
        api_calls=api_calls,
    )
    entries = _tree_entries(tree_payload, ref, config)
    snapshot.total_seen = len(entries)

    for entry in entries:
        path = str(entry["path"])
        size = int(entry.get("size") or 0)
        if entry.get("mode") == "120000":
            snapshot.skipped.append(SkippedFile(path, "symlink"))
            continue
        reason = skip_reason(path, size, config)
        if reason:
            snapshot.skipped.append(SkippedFile(path, reason))
            continue
        language = detect_language(path)
        snapshot.files.append(
            FileRecord(
                path=path,
                size=size,
                language=language,
                loc=estimate_loc(size, language),
                loc_estimated=True,
            )
        )

    snapshot.files.sort(key=lambda file: file.path)
    return snapshot


def _snapshot_from_archive(
    source: GitHubSource,
    ref: GitHubRef,
    config: Config,
    metadata: dict[str, Any],
) -> RepoSnapshot:
    snapshot = RepoSnapshot(
        label=ref.slug,
        kind="github",
        ref=ref.ref,
        loc_mode="exact",
        meta=metadata,
        api_calls=source.client.api_calls,
    )
    response = source.client.archive(ref.owner, ref.repo, ref.ref or "")
    total_read = 0
    stopped_early = False
    try:
        with tarfile.open(fileobj=response.raw, mode="r|gz") as archive:
            for member in archive:
                if not member.isfile():
                    continue
                parts = member.name.split("/", 1)
                if len(parts) != 2:
                    continue
                path = normalize_path(parts[1])
                if not path or not _within_subpath(path, ref.subpath):
                    continue
                snapshot.total_seen += 1

                if member.size > config.max_file_bytes:
                    snapshot.skipped.append(SkippedFile(path, "file too large"))
                    continue

                reason = skip_reason(path, member.size, config)
                if reason:
                    snapshot.skipped.append(SkippedFile(path, reason))
                    continue

                extracted = archive.extractfile(member)
                if extracted is None:
                    snapshot.skipped.append(SkippedFile(path, "unreadable archive entry"))
                    continue
                data = extracted.read(config.max_file_bytes + 1)
                total_read += len(data)

                if total_read > config.max_total_bytes:
                    stopped_early = True
                    break
                if len(data) > config.max_file_bytes:
                    snapshot.skipped.append(SkippedFile(path, "file too large"))
                    continue

                loc = count_loc_bytes(data)
                if loc is None:
                    snapshot.skipped.append(SkippedFile(path, "binary content"))
                    continue

                snapshot.files.append(
                    FileRecord(
                        path=path,
                        size=member.size,
                        language=detect_language(path),
                        loc=loc,
                        loc_estimated=False,
                        snippet=extract_snippet(data),
                    )
                )
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise SourceError(f"Failed to read GitHub archive: {exc}") from exc
    finally:
        response.close()

    if stopped_early:
        snapshot.add_warning(
            "Archive scan stopped at the total download limit; the city contains "
            "only the files read before the limit."
        )
    snapshot.files.sort(key=lambda file: file.path)
    return snapshot


class GitHubSource:
    def __init__(self, ref: GitHubRef) -> None:
        self.parsed = ref
        self.client = GitHubClient()

    def load(self, config: Config) -> RepoSnapshot:
        self.client = GitHubClient(config.token)
        ref_name = config.ref or self.parsed.ref
        metadata: dict[str, Any] = {}
        try:
            if ref_name is None:
                metadata = self.client.metadata(self.parsed.owner, self.parsed.repo)
                ref_name = str(metadata.get("default_branch") or "")
                if not ref_name:
                    raise SourceError("Could not determine the repository default branch.")
            tree_payload = self.client.tree(
                self.parsed.owner, self.parsed.repo, ref_name
            )
        except Exception:
            self.client.close()
            raise

        ref = GitHubRef(
            owner=self.parsed.owner,
            repo=self.parsed.repo,
            ref=ref_name,
            subpath=self.parsed.subpath,
        )
        truncated = bool(tree_payload.get("truncated"))
        repo_size_kb = metadata.get("size")
        repo_size_bytes = (
            int(repo_size_kb) * 1024
            if isinstance(repo_size_kb, (int, float))
            else None
        )
        mode = config.loc_mode

        if truncated:
            mode = "exact"
        elif mode == "auto":
            if repo_size_bytes is not None and repo_size_bytes > config.max_archive_bytes:
                mode = "estimate"
            else:
                mode = "exact"

        if mode == "exact" and repo_size_bytes is not None:
            if repo_size_bytes > config.max_archive_bytes:
                self.client.close()
                raise SourceError(
                    f"Repository archive is about {repo_size_bytes / 1024 / 1024:.1f} MB, "
                    f"above the {config.max_archive_mb:.0f} MB limit. Use "
                    "--loc-mode estimate or raise --max-archive-mb."
                )

        try:
            if mode == "exact":
                snapshot = _snapshot_from_archive(self, ref, config, metadata)
            else:
                snapshot = _snapshot_from_tree(
                    ref,
                    config,
                    tree_payload,
                    metadata,
                    self.client.api_calls,
                )
                if mode == "auto":
                    snapshot.loc_mode = "estimate"
                if repo_size_bytes is not None and repo_size_bytes > config.max_archive_bytes:
                    snapshot.add_warning(
                        "Large repository: LOC is estimated from blob sizes. "
                        "Use --loc-mode exact and raise --max-archive-mb for exact counts."
                    )
        finally:
            self.client.close()

        if truncated:
            snapshot.add_warning(
                "GitHub reported a truncated tree; file data was read from the archive."
            )
        return snapshot
