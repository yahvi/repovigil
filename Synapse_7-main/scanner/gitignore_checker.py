""".gitignore presence and common pattern checker."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from utils.file_utils import FileEntry, path_order, safe_read_text


COMMON_IGNORE_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (".env", (".env", ".env.*", "*.env")),
    ("__pycache__/", ("__pycache__", "__pycache__/", "*.py[cod]")),
    ("venv/ or .venv/", ("venv", "venv/", ".venv", ".venv/")),
    ("node_modules/", ("node_modules", "node_modules/")),
    ("*.log", ("*.log", "logs/", "log/")),
)


@dataclass(frozen=True)
class GitignoreResult:
    """Result of checking for .gitignore and common ignore rules."""

    present: bool
    path: Path | None
    is_empty: bool
    size_bytes: int
    nested_gitignores: tuple[Path, ...]
    patterns_checked: bool
    detected_patterns: tuple[str, ...]
    ignores_env: bool | None

    @property
    def status(self) -> str:
        if not self.present:
            return "Missing"
        if self.is_empty:
            return "Empty"
        return "Present"


def _parse_gitignore_patterns(text: str) -> tuple[tuple[str, ...], bool]:
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    normalized = {line.lstrip("./").rstrip("/") for line in lines}
    raw_set = set(lines)

    detected: list[str] = []
    for label, variants in COMMON_IGNORE_PATTERNS:
        for variant in variants:
            clean = variant.lstrip("./").rstrip("/")
            if variant in raw_set or clean in normalized:
                detected.append(label)
                break

    ignores_env = any(
        line in {".env", "/.env", ".env*", ".env.*", "*.env"}
        or line.startswith(".env.")
        for line in lines
        if not line.startswith("!")
    )
    return tuple(detected), ignores_env


def check_gitignore(
    files: list[FileEntry],
    local_root: Path | None = None,
    gitignore_text: str | None = None,
) -> GitignoreResult:
    """Check for a root-level .gitignore file and inspect common ignore patterns when local."""
    root_gitignore = next(
        (item for item in files if item.at_root and item.relative.name == ".gitignore"),
        None,
    )
    nested = tuple(
        sorted(
            (
                item.relative
                for item in files
                if not item.at_root and item.relative.name == ".gitignore"
            ),
            key=path_order,
        )
    )

    if root_gitignore is None:
        return GitignoreResult(
            present=False,
            path=None,
            is_empty=False,
            size_bytes=0,
            nested_gitignores=nested,
            patterns_checked=False,
            detected_patterns=(),
            ignores_env=None,
        )

    is_empty = root_gitignore.length == 0
    patterns_checked = False
    detected_patterns: tuple[str, ...] = ()
    ignores_env: bool | None = None

    if not is_empty:
        text = gitignore_text if gitignore_text is not None else (
            safe_read_text(local_root / root_gitignore.relative) if local_root is not None else None
        )
        if text is not None:
            patterns_checked = True
            detected_patterns, ignores_env = _parse_gitignore_patterns(text)

    return GitignoreResult(
        present=True,
        path=root_gitignore.relative,
        is_empty=is_empty,
        size_bytes=root_gitignore.length,
        nested_gitignores=nested,
        patterns_checked=patterns_checked,
        detected_patterns=detected_patterns,
        ignores_env=ignores_env,
    )
