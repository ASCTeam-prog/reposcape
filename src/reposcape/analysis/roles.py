from __future__ import annotations

from pathlib import PurePosixPath

STEPPED = "stepped"
HEX_TOWER = "hex"
OCTAGON_TOWER = "octagon"
BUNKER = "bunker"
CLASSIC = "classic"

TEST_DIRECTORIES = frozenset({"test", "tests", "__tests__", "spec", "specs"})
INTERFACE_DIRECTORIES = frozenset(
    {
        "ui",
        "gui",
        "views",
        "view",
        "components",
        "component",
        "interfaces",
        "interface",
        "pages",
        "layouts",
        "frontend",
        "widgets",
        "templates",
    }
)
INTERFACE_SUFFIXES = frozenset(
    {".tsx", ".jsx", ".vue", ".svelte", ".css", ".scss", ".sass", ".less"}
)
CONFIG_DOC_SUFFIXES = frozenset(
    {
        ".json",
        ".jsonc",
        ".json5",
        ".yaml",
        ".yml",
        ".toml",
        ".ini",
        ".cfg",
        ".conf",
        ".properties",
        ".md",
        ".mdx",
        ".rst",
        ".adoc",
        ".xml",
        ".xsl",
        ".xslt",
        ".txt",
    }
)
CONFIG_DOC_LANGUAGES = frozenset(
    {
        "JSON",
        "YAML",
        "TOML",
        "INI",
        "Markdown",
        "reStructuredText",
        "AsciiDoc",
        "XML",
        "Text",
    }
)


def is_test_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    name = parts[-1].lower() if parts else normalized.lower()
    stem = PurePosixPath(name).stem
    return (
        any(part.lower() in TEST_DIRECTORIES for part in parts[:-1])
        or name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
        or stem in {"conftest", "tests"}
    )


def is_interface_module(path: str) -> bool:
    normalized = path.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    name = parts[-1].lower() if parts else normalized.lower()
    suffix = PurePosixPath(name).suffix
    return any(
        part.lower() in INTERFACE_DIRECTORIES for part in parts[:-1]
    ) or suffix in INTERFACE_SUFFIXES


def is_config_or_documentation(path: str, language: str) -> bool:
    normalized = path.replace("\\", "/")
    name = PurePosixPath(normalized).name.lower()
    suffix = PurePosixPath(name).suffix
    return (
        suffix in CONFIG_DOC_SUFFIXES
        or language in CONFIG_DOC_LANGUAGES
        or name in {"readme", "license", "notice", "changelog", "authors"}
    )


def shape_for_file(path: str, language: str, loc: int) -> str:
    if is_test_path(path):
        return HEX_TOWER
    if is_config_or_documentation(path, language):
        return BUNKER
    if is_interface_module(path):
        return OCTAGON_TOWER
    if loc > 150:
        return STEPPED
    return CLASSIC
