from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from reposcape.config import Config
from reposcape.models import RepoSnapshot, SkippedFile

DEFAULT_EXCLUDED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".bzr",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        "node_modules",
        "bower_components",
        ".venv",
        "venv",
        "site-packages",
        "dist",
        "build",
        "target",
        ".next",
        ".nuxt",
        ".svelte-kit",
        ".idea",
        ".gradle",
        "vendor",
        "Pods",
        "DerivedData",
        "htmlcov",
        "coverage",
        ".cache",
    }
)

DEFAULT_GENERATED_FILENAMES = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "bun.lockb",
        "poetry.lock",
        "uv.lock",
        "Pipfile.lock",
        "composer.lock",
        "Cargo.lock",
        "go.sum",
        "Gemfile.lock",
        "mix.lock",
        "pubspec.lock",
        "flake.lock",
        ".coverage",
        "coverage.xml",
        ".DS_Store",
        "Thumbs.db",
    }
)

GENERATED_DIRECTORY_SUFFIXES = (
    ".egg-info",
    ".dist-info",
)

DEFAULT_GENERATED_GLOBS = (
    "reposcape_*.html",
    "*.min.js",
    "*.min.css",
    "*.min.mjs",
    "*.map",
    "*.pyc",
    "*.pyo",
    "*.class",
    "*.o",
    "*.obj",
    "*.a",
    "*.lib",
    "*.dll",
    "*.so",
    "*.dylib",
    "*.exe",
    "*.wasm",
    "*.sqlite",
    "*.sqlite3",
    "*.db",
)

BINARY_EXTENSIONS = frozenset(
    {
        "png",
        "jpg",
        "jpeg",
        "gif",
        "bmp",
        "tif",
        "tiff",
        "webp",
        "ico",
        "icns",
        "heic",
        "avif",
        "mp3",
        "wav",
        "ogg",
        "flac",
        "aac",
        "m4a",
        "mp4",
        "m4v",
        "avi",
        "mov",
        "mkv",
        "webm",
        "flv",
        "wmv",
        "pdf",
        "zip",
        "gz",
        "tgz",
        "bz2",
        "xz",
        "zst",
        "7z",
        "rar",
        "tar",
        "jar",
        "war",
        "ear",
        "whl",
        "egg",
        "apk",
        "ipa",
        "dmg",
        "iso",
        "woff",
        "woff2",
        "ttf",
        "otf",
        "eot",
        "class",
        "pyc",
        "pyo",
        "o",
        "obj",
        "a",
        "lib",
        "dll",
        "so",
        "dylib",
        "exe",
        "bin",
        "dat",
        "pak",
        "wasm",
        "sqlite",
        "sqlite3",
        "db",
        "psd",
        "ai",
        "sketch",
        "fig",
        "blend",
        "fbx",
        "glb",
        "gltf",
    }
)


def normalize_path(path: str) -> str:
    value = path.replace("\\", "/")
    while value.startswith("./"):
        value = value[2:]
    return value.strip("/")


def matches_any(path: str, patterns: tuple[str, ...]) -> bool:
    normalized = normalize_path(path)
    name = PurePosixPath(normalized).name
    return any(
        fnmatchcase(normalized, pattern) or fnmatchcase(name, pattern)
        for pattern in patterns
    )


def path_parts(path: str) -> tuple[str, ...]:
    return tuple(part for part in normalize_path(path).split("/") if part)


def is_generated_directory(name: str) -> bool:
    lowered = name.lower()
    return any(
        lowered.endswith(suffix) for suffix in GENERATED_DIRECTORY_SUFFIXES
    )


def has_excluded_directory(path: str) -> bool:
    return any(
        part in DEFAULT_EXCLUDED_DIRS or is_generated_directory(part)
        for part in path_parts(path)[:-1]
    )


def is_generated_path(path: str) -> bool:
    name = PurePosixPath(normalize_path(path)).name
    if name in DEFAULT_GENERATED_FILENAMES:
        return True
    return matches_any(path, DEFAULT_GENERATED_GLOBS)


def is_binary_extension(path: str) -> bool:
    suffix = PurePosixPath(normalize_path(path)).suffix.lower().lstrip(".")
    return bool(suffix) and suffix in BINARY_EXTENSIONS


def skip_reason(path: str, size: int, config: Config) -> str | None:
    normalized = normalize_path(path)
    if not normalized:
        return "empty path"
    if has_excluded_directory(normalized):
        return "ignored directory"
    if is_generated_path(normalized):
        return "generated file"
    if is_binary_extension(normalized):
        return "binary extension"
    if size > config.max_file_bytes:
        return "file too large"
    if config.excludes and matches_any(normalized, config.excludes):
        return "excluded by user"
    if config.includes and not matches_any(normalized, config.includes):
        return "not included"
    return None


def should_prune_directory(relative_path: str, config: Config) -> bool:
    normalized = normalize_path(relative_path)
    if not normalized:
        return False
    parts = path_parts(normalized)
    if any(
        part in DEFAULT_EXCLUDED_DIRS or is_generated_directory(part)
        for part in parts
    ):
        return True
    if config.excludes:
        name = PurePosixPath(normalized).name
        return any(
            fnmatchcase(normalized, pattern)
            or fnmatchcase(name, pattern)
            or fnmatchcase(f"{normalized}/*", pattern)
            for pattern in config.excludes
        )
    return False


def limit_snapshot_files(snapshot: RepoSnapshot, max_files: int) -> None:
    if max_files <= 0 or len(snapshot.files) <= max_files:
        return
    ordered = sorted(
        snapshot.files,
        key=lambda file: (file.loc, file.size, file.path),
        reverse=True,
    )
    kept = ordered[:max_files]
    dropped = ordered[max_files:]
    snapshot.files = sorted(kept, key=lambda file: file.path)
    snapshot.skipped.extend(
        SkippedFile(file.path, "file limit") for file in dropped
    )
    snapshot.add_warning(
        f"File limit reached: kept the {max_files:,} largest files by LOC; "
        f"{len(dropped):,} files were omitted."
    )
