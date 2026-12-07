from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath

from reposcape.analysis.filtering import normalize_path
from reposcape.models import FileRecord


@dataclass(slots=True)
class DirectoryNode:
    name: str
    path: str
    files: list[FileRecord] = field(default_factory=list)
    children: dict[str, DirectoryNode] = field(default_factory=dict)
    total_size: int = 0
    total_loc: int = 0

    def recalculate(self) -> None:
        total_size = sum(file.size for file in self.files)
        total_loc = sum(file.loc for file in self.files)
        for child in self.children.values():
            child.recalculate()
            total_size += child.total_size
            total_loc += child.total_loc
        self.total_size = total_size
        self.total_loc = total_loc

    def walk(self) -> list[DirectoryNode]:
        nodes = [self]
        for child in self.children.values():
            nodes.extend(child.walk())
        return nodes


def build_directory_tree(files: list[FileRecord], root_name: str = ".") -> DirectoryNode:
    root = DirectoryNode(name=root_name, path="")
    for file in files:
        normalized = normalize_path(file.path)
        parts = PurePosixPath(normalized).parts
        if not parts:
            continue
        node = root
        for part in parts[:-1]:
            child_path = f"{node.path}/{part}".strip("/")
            node = node.children.setdefault(
                part, DirectoryNode(name=part, path=child_path)
            )
        node.files.append(file)
    root.recalculate()
    return root


def district_key(path: str, depth: int = 1) -> str:
    parts = PurePosixPath(normalize_path(path)).parts
    directories = parts[:-1]
    if not directories or depth <= 0:
        return "(root)"
    return "/".join(directories[:depth])


def group_by_district(
    files: list[FileRecord], depth: int = 1
) -> dict[str, list[FileRecord]]:
    groups: dict[str, list[FileRecord]] = {}
    for file in files:
        key = district_key(file.path, depth)
        groups.setdefault(key, []).append(file)
    return {key: groups[key] for key in sorted(groups)}
