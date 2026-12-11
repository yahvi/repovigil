"""Licence file checker for repository scans."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from utils.file_utils import FileEntry


LICENSE_NAMES = (
    "license",
    "license.md",
    "license.txt",
    "licence",
    "licence.md",
    "licence.txt",
    "copying",
    "copying.txt",
)


@dataclass(frozen=True)
class LicenseResult:
    """Result of checking for a software licence file at the repository root."""

    present: bool
    path: Path | None
    is_empty: bool
    size_bytes: int

    @property
    def status(self) -> str:
        if not self.present:
            return "Missing"
        if self.is_empty:
            return "Empty"
        return "Present"


def check_license(files: list[FileEntry]) -> LicenseResult:
    """Check case-insensitively for common LICENSE/LICENCE files at the repository root."""
    root_files = {item.relative.name: item for item in files if item.at_root}
    casefolded: dict[str, FileEntry] = {}
    for name in sorted(root_files, key=lambda n: (n.casefold(), n)):
        casefolded.setdefault(name.casefold(), root_files[name])

    matched: FileEntry | None = None
    for candidate in LICENSE_NAMES:
        if candidate in casefolded:
            matched = casefolded[candidate]
            break

    if matched is None:
        return LicenseResult(present=False, path=None, is_empty=False, size_bytes=0)

    return LicenseResult(
        present=True,
        path=matched.relative,
        is_empty=matched.length == 0,
        size_bytes=matched.length,
    )
