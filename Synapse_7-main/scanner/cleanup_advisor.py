"""Read-only cleanup advisor suggesting unnecessary, temporary, or bloated files for manual review."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from scanner.large_file_detector import LargeFileResult
from utils.file_utils import FileEntry, format_bytes, path_order


_JUNK_FILENAMES = frozenset({".ds_store", "thumbs.db", "desktop.ini"})
_JUNK_SUFFIXES = frozenset({".tmp", ".bak", ".old", ".orig", ".swp", ".swo", ".log", ".dmp", ".pyc", ".pyo"})
_TEMP_DIR_NAMES = frozenset({"temp", "tmp", "backup", "backups", "cache", "logs"})
_ARCHIVE_SUFFIXES = frozenset({".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar"})


@dataclass(frozen=True)
class CleanupSuggestion:
    """Advisory suggestion for a potentially unnecessary file or folder (never auto-deletes)."""

    path: str
    category: str
    reason: str
    size_label: str
    suggested_action: str


def suggest_cleanups(
    files: list[FileEntry],
    large_files: LargeFileResult,
    excluded_paths: tuple[Path, ...],
) -> tuple[CleanupSuggestion, ...]:
    """Identify bloated, temporary, backup, OS-junk, or generated entries for manual cleanup review."""
    suggestions: list[CleanupSuggestion] = []
    seen_paths: set[str] = set()

    # 1. Oversized files (archives, datasets, large binaries)
    for item in large_files.oversized:
        p_str = item.relative_path
        seen_paths.add(p_str)
        suffix = Path(p_str).suffix.casefold()
        if suffix in _ARCHIVE_SUFFIXES:
            reason = f"Archive file ({format_bytes(item.size_bytes)}) exceeds {large_files.threshold_mib:g} MiB threshold."
            action = "Verify whether this backup/archive is needed; remove it from the repository or add `*.zip` to `.gitignore`."
            category = "Oversized Archive"
        else:
            reason = f"Large asset ({format_bytes(item.size_bytes)}) exceeds {large_files.threshold_mib:g} MiB threshold."
            action = "Check if this file is required in Git; consider removing it, using Git LFS, or storing externally."
            category = "Oversized File"
        suggestions.append(
            CleanupSuggestion(
                path=p_str,
                category=category,
                reason=reason,
                size_label=format_bytes(item.size_bytes),
                suggested_action=action,
            )
        )

    # 2. Temporary, backup, log, and OS metadata files
    for entry in sorted(files, key=lambda e: path_order(e.relative)):
        p_str = entry.relative.as_posix()
        if p_str in seen_paths:
            continue
        name_cf = entry.relative.name.casefold()
        suffix_cf = entry.relative.suffix.casefold()
        parent_parts_cf = {part.casefold() for part in entry.relative.parts[:-1]}

        if name_cf in _JUNK_FILENAMES:
            seen_paths.add(p_str)
            suggestions.append(
                CleanupSuggestion(
                    path=p_str,
                    category="OS Junk File",
                    reason="Operating-system metadata file is unnecessary in source repositories.",
                    size_label=format_bytes(entry.length),
                    suggested_action=f"Delete `{entry.relative.name}` locally and add `{entry.relative.name}` to `.gitignore`.",
                )
            )
        elif suffix_cf in _JUNK_SUFFIXES:
            seen_paths.add(p_str)
            suggestions.append(
                CleanupSuggestion(
                    path=p_str,
                    category="Temp / Backup / Log",
                    reason=f"Temporary, backup, or log file (`*{suffix_cf}`) usually does not belong in version control.",
                    size_label=format_bytes(entry.length),
                    suggested_action=f"Confirm it is unneeded, remove manually if disposable, and ignore `*{suffix_cf}` in `.gitignore`.",
                )
            )
        elif parent_parts_cf & _TEMP_DIR_NAMES:
            seen_paths.add(p_str)
            suggestions.append(
                CleanupSuggestion(
                    path=p_str,
                    category="Temp / Backup Folder",
                    reason="Located inside a temporary, cache, backup, or log directory.",
                    size_label=format_bytes(entry.length),
                    suggested_action="Review this folder before sharing or zipping the project and exclude generated outputs.",
                )
            )

    # 3. Unintended empty files (skip __init__.py and .gitkeep)
    for entry in large_files.empty_files:
        p_str = entry.relative.as_posix()
        if p_str in seen_paths:
            continue
        if entry.relative.name.casefold() in {"__init__.py", ".gitkeep", ".keep"}:
            continue
        seen_paths.add(p_str)
        suggestions.append(
            CleanupSuggestion(
                path=p_str,
                category="Empty Placeholder",
                reason="Zero-byte file has no content and may be an abandoned placeholder.",
                size_label="0 B",
                suggested_action="Either populate this file or remove it manually if no longer needed.",
            )
        )

    # 4. Generated / dependency directories found on disk (excluded from normal scan)
    for folder in excluded_paths:
        if folder.name.casefold() in {".git", ".hg", ".svn"}:
            continue
        p_str = f"{folder.as_posix()}/"
        suggestions.append(
            CleanupSuggestion(
                path=p_str,
                category="Generated / Environment Folder",
                reason="Local cache, build output, or virtual environment directory detected on disk.",
                size_label="Directory",
                suggested_action="Keep excluded in `.gitignore` and omit when zipping or submitting the repository.",
            )
        )

    return tuple(suggestions)
