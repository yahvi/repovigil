"""Large file and empty file detector based on regular file metadata."""

from __future__ import annotations

from dataclasses import dataclass

from utils.file_utils import FileEntry, bytes_to_mib, path_order


ONE_MIB = 1024 * 1024


@dataclass(frozen=True)
class LargeFileItem:
    """Metadata for a single oversized file."""

    relative_path: str
    size_bytes: int
    size_mib: float


@dataclass(frozen=True)
class LargeFileResult:
    """Summary of regular file sizes relative to the configured threshold."""

    threshold_mib: float
    threshold_bytes: int
    regular_file_count: int
    total_bytes: int
    largest_bytes: int
    largest_path: str | None
    oversized: tuple[LargeFileItem, ...]
    empty_files: tuple[FileEntry, ...]


def detect_large_files(
    files: list[FileEntry],
    threshold_mib: float = 1.0,
) -> LargeFileResult:
    """
    Evaluate regular file sizes against `threshold_mib` (strictly greater than threshold).

    Safely handles empty repositories (0 files) and counts only regular files, not directories.
    """
    threshold_bytes = int(round(threshold_mib * ONE_MIB))
    regular_count = len(files)
    total_bytes = sum(item.length for item in files)

    if not files:
        return LargeFileResult(
            threshold_mib=threshold_mib,
            threshold_bytes=threshold_bytes,
            regular_file_count=0,
            total_bytes=0,
            largest_bytes=0,
            largest_path=None,
            oversized=(),
            empty_files=(),
        )

    largest_item = max(files, key=lambda item: (item.length, item.relative.as_posix()))
    oversized_entries = [item for item in files if item.length > threshold_bytes]
    oversized_entries.sort(key=lambda item: (-item.length, path_order(item.relative)))

    oversized = tuple(
        LargeFileItem(
            relative_path=item.relative.as_posix(),
            size_bytes=item.length,
            size_mib=round(bytes_to_mib(item.length), 2),
        )
        for item in oversized_entries
    )
    empty_files = tuple(
        sorted((item for item in files if item.length == 0), key=lambda item: path_order(item.relative))
    )

    return LargeFileResult(
        threshold_mib=threshold_mib,
        threshold_bytes=threshold_bytes,
        regular_file_count=regular_count,
        total_bytes=total_bytes,
        largest_bytes=largest_item.length,
        largest_path=largest_item.relative.as_posix(),
        oversized=oversized,
        empty_files=empty_files,
    )
