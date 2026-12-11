"""Repo X-Ray structural analyzer: file category breakdown and directory tree."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scanner.env_detector import is_sensitive_env_path, is_template_env_path
from scanner.test_checker import TEST_DIR_NAMES, TestDetectionResult
from utils.file_utils import FileEntry, path_order


_SOURCE_EXTENSIONS = frozenset(
    {
        ".py",
        ".pyi",
        ".js",
        ".mjs",
        ".cjs",
        ".ts",
        ".tsx",
        ".jsx",
        ".java",
        ".c",
        ".cpp",
        ".cc",
        ".h",
        ".hpp",
        ".cs",
        ".go",
        ".rs",
        ".rb",
        ".php",
        ".swift",
        ".kt",
        ".scala",
        ".html",
        ".htm",
        ".css",
        ".scss",
        ".sass",
        ".sql",
        ".sh",
        ".bash",
        ".ps1",
    }
)

_DOC_EXTENSIONS = frozenset({".md", ".markdown", ".rst", ".adoc", ".txt"})
_DOC_PREFIXES = ("readme", "license", "licence", "copying", "changelog", "contributing", "authors")

_CONFIG_NAMES = frozenset(
    {
        ".gitignore",
        ".gitattributes",
        ".gitmodules",
        ".editorconfig",
        ".flake8",
        ".pylintrc",
        ".prettierrc",
        ".eslintrc",
        "dockerfile",
        "makefile",
        "procfile",
        "requirements.txt",
        "requirements-dev.txt",
        "pyproject.toml",
        "setup.cfg",
        "package.json",
        "package-lock.json",
        "tsconfig.json",
        "pytest.ini",
        "tox.ini",
    }
)
_CONFIG_EXTENSIONS = frozenset({".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".json", ".lock"})


@dataclass(frozen=True)
class XRayResult:
    """Project structure summary, category counts, and nested directory tree."""

    total_files: int
    total_folders: int
    categories: dict[str, int]
    tree: dict[str, Any]


def classify_file_category(relative: Path, test_files_set: set[Path]) -> str:
    """Classify a file path into Source code, Tests, Documentation, Configuration, or Other."""
    if relative in test_files_set:
        return "Tests"

    parts_cf = [part.casefold() for part in relative.parts[:-1]]
    if any(part in TEST_DIR_NAMES for part in parts_cf):
        return "Tests"

    name_cf = relative.name.casefold()
    suffix_cf = relative.suffix.casefold()

    if (
        is_sensitive_env_path(relative)
        or is_template_env_path(relative)
        or name_cf in _CONFIG_NAMES
        or name_cf.startswith("requirements") and suffix_cf == ".txt"
        or suffix_cf in _CONFIG_EXTENSIONS
    ):
        return "Configuration"

    if (
        any(name_cf.startswith(prefix) for prefix in _DOC_PREFIXES)
        or "docs" in parts_cf
        or "doc" in parts_cf
        or suffix_cf in _DOC_EXTENSIONS
    ):
        return "Documentation"

    if suffix_cf in _SOURCE_EXTENSIONS:
        return "Source code"

    return "Other"


def _build_tree(
    repo_name: str,
    files: list[FileEntry],
    dir_paths: set[Path],
    file_categories: dict[Path, str],
) -> dict[str, Any]:
    root: dict[str, Any] = {
        "name": repo_name,
        "path": ".",
        "type": "dir",
        "children": {},
    }

    def ensure_dir(rel_dir: Path) -> dict[str, Any]:
        node = root
        built_parts: list[str] = []
        for part in rel_dir.parts:
            built_parts.append(part)
            children = node["children"]
            if part not in children:
                children[part] = {
                    "name": part,
                    "path": "/".join(built_parts),
                    "type": "dir",
                    "children": {},
                }
            node = children[part]
        return node

    for d_path in sorted(dir_paths, key=path_order):
        ensure_dir(d_path)

    for entry in sorted(files, key=lambda e: path_order(e.relative)):
        parent = ensure_dir(entry.relative.parent) if entry.relative.parent != Path(".") else root
        parent["children"][entry.relative.name] = {
            "name": entry.relative.name,
            "path": entry.relative.as_posix(),
            "type": "file",
            "size_bytes": entry.length,
            "category": file_categories.get(entry.relative, "Other"),
            "is_env": is_sensitive_env_path(entry.relative),
        }

    def finalize(node: dict[str, Any]) -> dict[str, Any]:
        if node["type"] == "file":
            return node
        raw_children = list(node["children"].values())
        dirs = sorted((c for c in raw_children if c["type"] == "dir"), key=lambda c: c["name"].casefold())
        leafs = sorted((c for c in raw_children if c["type"] == "file"), key=lambda c: c["name"].casefold())
        return {
            "name": node["name"],
            "path": node["path"],
            "type": "dir",
            "children": [finalize(child) for child in (*dirs, *leafs)],
        }

    return finalize(root)


def analyze_xray(
    repo_name: str,
    entries: list[FileEntry],
    tests: TestDetectionResult,
) -> XRayResult:
    """Compute file category counts, folder count, and directory tree from scanned entries."""
    files = [entry for entry in entries if not entry.directory]
    dir_paths: set[Path] = {entry.relative for entry in entries if entry.directory}
    for f in files:
        for parent in f.relative.parents:
            if parent != Path("."):
                dir_paths.add(parent)

    categories: dict[str, int] = {
        "Source code": 0,
        "Tests": 0,
        "Documentation": 0,
        "Configuration": 0,
        "Other": 0,
    }
    test_files_set = set(tests.test_files)
    file_categories: dict[Path, str] = {}

    for entry in files:
        cat = classify_file_category(entry.relative, test_files_set)
        categories[cat] += 1
        file_categories[entry.relative] = cat

    tree = _build_tree(repo_name, files, dir_paths, file_categories)

    return XRayResult(
        total_files=len(files),
        total_folders=len(dir_paths),
        categories=categories,
        tree=tree,
    )
