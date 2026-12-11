"""Safe filesystem traversal, path ordering, and size formatting helpers."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass, field
from pathlib import Path


DEFAULT_EXCLUDED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        "node_modules",
        ".venv",
        "venv",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        "dist",
        "build",
    }
)


@dataclass(frozen=True)
class FileEntry:
    """Metadata for a single scanned file or directory entry."""

    relative: Path
    length: int
    directory: bool = False

    @property
    def at_root(self) -> bool:
        return len(self.relative.parts) == 1


@dataclass(frozen=True)
class ScanProblem:
    """Represents a filesystem read problem encountered during scanning."""

    relative: Path
    operation: str
    reason: str


@dataclass
class TraverseResult:
    """Collected entries, exclusions, and read diagnostics from a directory scan."""

    root: Path
    entries: list[FileEntry] = field(default_factory=list)
    ignored_folders: list[Path] = field(default_factory=list)
    skipped_links: list[Path] = field(default_factory=list)
    skipped_special: list[Path] = field(default_factory=list)
    folders_read: int = 0
    problems: list[ScanProblem] = field(default_factory=list)
    truncated: bool = False
    truncation_reason: str | None = None

    @property
    def files(self) -> list[FileEntry]:
        return [entry for entry in self.entries if not entry.directory]


def path_order(relative: Path) -> tuple[str, str]:
    """Deterministic case-insensitive POSIX path sort key."""
    text = relative.as_posix()
    return text.casefold(), text


def bytes_to_mib(size_bytes: int) -> float:
    """Convert bytes to MiB using 1 MiB = 1024 * 1024 bytes."""
    return size_bytes / (1024 * 1024)


def format_bytes(size_bytes: int) -> str:
    """Format byte counts into a clean human-readable string."""
    if size_bytes < 1024:
        return f"{size_bytes:,} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KiB"
    if size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MiB"
    return f"{size_bytes / (1024 * 1024 * 1024):.2f} GiB"


def is_env_filename(name: str) -> bool:
    """Return True if a filename is .env or a .env.* variant (including templates)."""
    lowered = name.casefold()
    return lowered == ".env" or lowered.startswith(".env.")


def safe_read_text(path: Path, max_bytes: int = 65536) -> str | None:
    """
    Safely read up to `max_bytes` of UTF-8 text from non-secret configuration/doc files.

    Security rule: never read `.env` or `.env.*` files.
    """
    if is_env_filename(path.name):
        return None
    try:
        if not path.is_file():
            return None
        with path.open("rb") as handle:
            raw = handle.read(max_bytes)
        return raw.decode("utf-8", errors="replace")
    except OSError:
        return None


def _describe_os_error(exc: OSError) -> str:
    if isinstance(exc, FileNotFoundError):
        return "entry disappeared"
    if isinstance(exc, PermissionError):
        return "permission denied"
    return exc.strerror or type(exc).__name__


def _read_folder(folder: Path) -> list[os.DirEntry[str]]:
    with os.scandir(folder) as items:
        return sorted(items, key=lambda item: (item.name.casefold(), item.name))


def _is_normal_folder(path: Path) -> bool:
    # Detect junctions or mapped paths that resolve outside their nominal location.
    return path.resolve() == path


def traverse_directory(
    root: Path,
    excluded_dirs: frozenset[str] = DEFAULT_EXCLUDED_DIRS,
    max_files: int = 50_000,
    max_depth: int = 30,
) -> TraverseResult:
    """
    Safely traverse a local directory without following symlinks or executing files.
    """
    result = TraverseResult(root=root)
    pending: list[tuple[Path, int]] = [(root, 0)]
    excluded_casefold = {name.casefold() for name in excluded_dirs}
    file_count = 0

    while pending:
        folder, depth = pending.pop()
        try:
            dir_entries = _read_folder(folder)
        except OSError as exc:
            if folder == root:
                raise
            result.problems.append(
                ScanProblem(folder.relative_to(root), "list folder", _describe_os_error(exc))
            )
            continue

        result.folders_read += 1
        next_folders: list[tuple[Path, int]] = []

        for entry in dir_entries:
            path = Path(entry.path)
            relative = path.relative_to(root)
            try:
                if entry.is_symlink():
                    result.skipped_links.append(relative)
                    continue

                details = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(details.st_mode):
                    if entry.name.casefold() in excluded_casefold:
                        result.ignored_folders.append(relative)
                        continue
                    if not _is_normal_folder(path):
                        result.skipped_links.append(relative)
                        continue
                    if depth + 1 > max_depth:
                        result.truncated = True
                        result.truncation_reason = (
                            f"Directory depth exceeded safety limit ({max_depth} levels)."
                        )
                        continue
                    result.entries.append(FileEntry(relative, details.st_size, directory=True))
                    next_folders.append((path, depth + 1))
                elif stat.S_ISREG(details.st_mode):
                    if relative == Path(".git"):
                        continue
                    file_count += 1
                    if file_count > max_files:
                        result.truncated = True
                        result.truncation_reason = (
                            f"Scan stopped after safety limit of {max_files:,} files."
                        )
                        pending.clear()
                        break
                    result.entries.append(FileEntry(relative, details.st_size, directory=False))
                else:
                    result.skipped_special.append(relative)
            except OSError as exc:
                result.problems.append(
                    ScanProblem(relative, "read details", _describe_os_error(exc))
                )
            except RuntimeError:
                result.skipped_links.append(relative)

        if not result.truncated:
            pending.extend(reversed(next_folders))

    result.entries.sort(key=lambda item: path_order(item.relative))
    result.problems.sort(key=lambda problem: path_order(problem.relative))
    for paths in (result.ignored_folders, result.skipped_links, result.skipped_special):
        paths.sort(key=path_order)
    return result
