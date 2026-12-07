from __future__ import annotations

from reposcape.config import Config
from reposcape.sources.github import (
    GitHubRef,
    _snapshot_from_tree,
    parse_github_url,
)


def test_parse_github_url_variants() -> None:
    assert parse_github_url("https://github.com/octocat/Hello-World") == GitHubRef(
        "octocat", "Hello-World"
    )
    assert parse_github_url("https://github.com/octocat/Hello-World.git") == GitHubRef(
        "octocat", "Hello-World"
    )
    assert parse_github_url("github.com/octocat/Hello-World/") == GitHubRef(
        "octocat", "Hello-World"
    )
    assert parse_github_url(
        "https://www.github.com/octocat/Hello-World/tree/main/src/app"
    ) == GitHubRef("octocat", "Hello-World", "main", "src/app")
    assert parse_github_url(
        "git@github.com:octocat/Hello-World.git"
    ) == GitHubRef("octocat", "Hello-World")


def test_parse_github_url_rejects_non_github() -> None:
    assert parse_github_url("https://gitlab.com/user/repo") is None
    assert parse_github_url("https://github.com/only-owner") is None
    assert parse_github_url("not a url") is None


def test_snapshot_from_tree_filters_and_estimates() -> None:
    ref = GitHubRef("owner", "repo", "main")
    config = Config(source="owner/repo")
    tree = {
        "sha": "abc",
        "truncated": False,
        "tree": [
            {
                "path": "src/app.py",
                "type": "blob",
                "size": 300,
                "mode": "100644",
            },
            {
                "path": "src/logo.png",
                "type": "blob",
                "size": 500,
                "mode": "100644",
            },
            {
                "path": "node_modules/pkg/index.js",
                "type": "blob",
                "size": 100,
                "mode": "100644",
            },
            {"path": "src", "type": "tree", "mode": "040000"},
            {
                "path": "link.py",
                "type": "blob",
                "size": 10,
                "mode": "120000",
            },
        ],
    }

    snapshot = _snapshot_from_tree(
        ref,
        config,
        tree,
        {"default_branch": "main"},
        api_calls=2,
    )

    assert snapshot.loc_mode == "estimate"
    assert snapshot.api_calls == 2
    assert [file.path for file in snapshot.files] == ["src/app.py"]
    assert snapshot.files[0].loc_estimated
    assert snapshot.files[0].loc == 10
    reasons = {item.reason for item in snapshot.skipped}
    assert "binary extension" in reasons
    assert "ignored directory" in reasons
    assert "symlink" in reasons


def test_snapshot_from_tree_respects_subpath() -> None:
    ref = GitHubRef("owner", "repo", "main", "src")
    config = Config(source="owner/repo")
    tree = {
        "tree": [
            {"path": "src/a.py", "type": "blob", "size": 30, "mode": "100644"},
            {"path": "tests/test_a.py", "type": "blob", "size": 30, "mode": "100644"},
        ]
    }
    snapshot = _snapshot_from_tree(ref, config, tree, {}, 2)
    assert [file.path for file in snapshot.files] == ["src/a.py"]
