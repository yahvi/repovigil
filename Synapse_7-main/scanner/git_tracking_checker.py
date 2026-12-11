"""Git tracking checker comparing detected .env paths against Git index and HEAD."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from scanner.env_detector import is_sensitive_env_path
from utils.file_utils import path_order


@dataclass(frozen=True)
class GitTrackingResult:
    """Comparison between local/on-disk .env paths and Git-tracked paths."""

    available: bool
    git_state_checked: str
    note: str | None
    tracked_env_paths: tuple[Path, ...]
    head_env_paths: tuple[Path, ...]
    tracked_and_on_disk: tuple[Path, ...]
    committed_only: tuple[Path, ...]
    on_disk_only: tuple[Path, ...]


def find_git_executable() -> Path | None:
    """Locate the system git executable safely using absolute PATH directories."""
    search_paths = [
        directory for directory in os.get_exec_path() if Path(directory).is_absolute()
    ]
    program = shutil.which("git", path=os.pathsep.join(search_paths) if search_paths else None)
    if program is None:
        return None
    path = Path(program)
    return path if path.is_absolute() else None


def sanitized_git_env() -> dict[str, str]:
    """Return a clean environment dict that prevents Git from reading parent GIT_* vars."""
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("GIT_")
    }
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def _decode_nul_paths(raw: bytes) -> tuple[Path, ...]:
    paths: list[Path] = []
    for chunk in raw.split(b"\0"):
        if chunk:
            parts = PurePosixPath(os.fsdecode(chunk)).parts
            if parts:
                paths.append(Path(*parts))
    return tuple(paths)


def _run_git(program: Path, root: Path, args: list[str]) -> subprocess.CompletedProcess[bytes] | None:
    try:
        return subprocess.run(
            [os.fspath(program), "--no-pager", "-C", os.fspath(root), *args],
            check=False,
            capture_output=True,
            timeout=5,
            stdin=subprocess.DEVNULL,
            env=sanitized_git_env(),
        )
    except (subprocess.TimeoutExpired, OSError):
        return None


def check_git_tracking_snapshot(
    sensitive_on_disk: tuple[Path, ...],
) -> GitTrackingResult:
    """Report .env paths found in a browser-selected folder snapshot (Git index not available remotely)."""
    present = tuple(sorted(set(sensitive_on_disk), key=path_order))
    return GitTrackingResult(
        available=False,
        git_state_checked="Browser folder snapshot (disk paths only; Git index unavailable)",
        note="Folder uploaded as metadata snapshot from browser. Showing .env paths found on disk.",
        tracked_env_paths=(),
        head_env_paths=(),
        tracked_and_on_disk=(),
        committed_only=(),
        on_disk_only=present,
    )


def check_git_tracking_local(
    root: Path,
    sensitive_on_disk: tuple[Path, ...],
) -> GitTrackingResult:
    """
    Compare detected sensitive .env paths against Git index (`git ls-files`) and `HEAD`.
    """
    present = set(sensitive_on_disk)

    if not (root / ".git").exists():
        return GitTrackingResult(
            available=False,
            git_state_checked="Not a Git repository (disk paths only)",
            note="No Git checkout detected here. Showing .env paths found on disk.",
            tracked_env_paths=(),
            head_env_paths=(),
            tracked_and_on_disk=(),
            committed_only=(),
            on_disk_only=tuple(sorted(present, key=path_order)),
        )

    program = find_git_executable()
    if program is None:
        return GitTrackingResult(
            available=False,
            git_state_checked="Git executable unavailable (disk paths only)",
            note="Git was unavailable on PATH. Showing .env paths found on disk.",
            tracked_env_paths=(),
            head_env_paths=(),
            tracked_and_on_disk=(),
            committed_only=(),
            on_disk_only=tuple(sorted(present, key=path_order)),
        )

    ls_files_proc = _run_git(program, root, ["ls-files", "-z"])
    ls_tree_proc = _run_git(program, root, ["ls-tree", "-r", "--name-only", "-z", "HEAD"])

    if ls_files_proc is None or ls_files_proc.returncode != 0:
        return GitTrackingResult(
            available=False,
            git_state_checked="Git query failed (disk paths only)",
            note="Could not inspect Git tracked files. Showing .env paths found on disk.",
            tracked_env_paths=(),
            head_env_paths=(),
            tracked_and_on_disk=(),
            committed_only=(),
            on_disk_only=tuple(sorted(present, key=path_order)),
        )

    index_paths = tuple(
        sorted(
            (p for p in _decode_nul_paths(ls_files_proc.stdout) if is_sensitive_env_path(p)),
            key=path_order,
        )
    )

    head_ok = ls_tree_proc is not None and ls_tree_proc.returncode == 0
    if head_ok:
        head_paths = tuple(
            sorted(
                (p for p in _decode_nul_paths(ls_tree_proc.stdout) if is_sensitive_env_path(p)),
                key=path_order,
            )
        )
        state_desc = "Git index (git ls-files) and HEAD commit (git ls-tree)"
    else:
        head_paths = ()
        state_desc = "Git index (git ls-files); no HEAD commit yet"

    tracked_set = set(index_paths) | set(head_paths)
    tracked_and_on_disk = tuple(sorted(present & tracked_set, key=path_order))
    committed_only = tuple(sorted(tracked_set - present, key=path_order))
    on_disk_only = tuple(sorted(present - tracked_set, key=path_order))

    return GitTrackingResult(
        available=True,
        git_state_checked=state_desc,
        note=None,
        tracked_env_paths=tuple(sorted(tracked_set, key=path_order)),
        head_env_paths=head_paths,
        tracked_and_on_disk=tracked_and_on_disk,
        committed_only=committed_only,
        on_disk_only=on_disk_only,
    )


def check_git_tracking_remote(
    sensitive_paths: tuple[Path, ...],
    branch: str,
) -> GitTrackingResult:
    """For a GitHub branch tree scan, every returned path is tracked on that branch."""
    tracked = tuple(sorted(set(sensitive_paths), key=path_order))
    return GitTrackingResult(
        available=True,
        git_state_checked=f"GitHub remote tree (branch '{branch}')",
        note=None,
        tracked_env_paths=tracked,
        head_env_paths=tracked,
        tracked_and_on_disk=tracked,
        committed_only=(),
        on_disk_only=(),
    )
