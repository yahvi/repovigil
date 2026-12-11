"""Documentation (README) checker for repository scans."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from utils.file_utils import FileEntry, path_order, safe_read_text


README_NAMES = (
    "readme.md",
    "readme",
    "readme.rst",
    "readme.txt",
    "readme.adoc",
    "readme.markdown",
)

_SECTION_PATTERNS = {
    "description": re.compile(r"(?im)^(#+\s*(overview|about|description|introduction)|repo\b|project\b)"),
    "installation": re.compile(r"(?im)^(#+\s*(install|installation|setup|getting started|requirements)|.*pip install|.*npm install)"),
    "usage": re.compile(r"(?im)^(#+\s*(usage|how to run|examples|quickstart|running)|.*python\s+\S+)"),
}


@dataclass(frozen=True)
class DocumentationResult:
    """Result of checking repository documentation files."""

    present: bool
    path: Path | None
    is_empty: bool
    size_bytes: int
    nested_readmes: tuple[Path, ...]
    sections_checked: bool
    sections_found: tuple[str, ...]

    @property
    def status(self) -> str:
        if not self.present:
            return "Missing"
        if self.is_empty:
            return "Empty"
        return "Present"


def check_documentation(
    files: list[FileEntry],
    local_root: Path | None = None,
    readme_text: str | None = None,
) -> DocumentationResult:
    """Check for a root-level README file, verify non-empty status, and inspect key sections locally."""
    root_files = {item.relative.name: item for item in files if item.at_root}
    casefolded: dict[str, FileEntry] = {}
    for name in sorted(root_files, key=lambda n: (n.casefold(), n)):
        casefolded.setdefault(name.casefold(), root_files[name])

    readme_entry: FileEntry | None = None
    for candidate in README_NAMES:
        if candidate in casefolded:
            readme_entry = casefolded[candidate]
            break

    readme_name_set = set(README_NAMES)
    nested = tuple(
        sorted(
            (
                item.relative
                for item in files
                if not item.at_root and item.relative.name.casefold() in readme_name_set
            ),
            key=path_order,
        )
    )

    if readme_entry is None:
        return DocumentationResult(
            present=False,
            path=None,
            is_empty=False,
            size_bytes=0,
            nested_readmes=nested,
            sections_checked=False,
            sections_found=(),
        )

    is_empty = readme_entry.length == 0
    sections_checked = False
    sections_found: list[str] = []

    if not is_empty:
        text = readme_text if readme_text is not None else (
            safe_read_text(local_root / readme_entry.relative) if local_root is not None else None
        )
        if text is not None:
            sections_checked = True
            for section_name, pattern in _SECTION_PATTERNS.items():
                if pattern.search(text):
                    sections_found.append(section_name)

    return DocumentationResult(
        present=True,
        path=readme_entry.relative,
        is_empty=is_empty,
        size_bytes=readme_entry.length,
        nested_readmes=nested,
        sections_checked=sections_checked,
        sections_found=tuple(sections_found),
    )
