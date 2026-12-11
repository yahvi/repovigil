"""Repository scanner orchestrator supporting both local folders and GitHub URLs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from scanner.cleanup_advisor import CleanupSuggestion, suggest_cleanups
from scanner.documentation_checker import DocumentationResult, check_documentation
from scanner.env_detector import EnvDetectionResult, detect_env_files
from scanner.git_tracking_checker import (
    GitTrackingResult,
    check_git_tracking_local,
    check_git_tracking_remote,
    check_git_tracking_snapshot,
)
from scanner.gitignore_checker import GitignoreResult, check_gitignore
from scanner.large_file_detector import LargeFileResult, detect_large_files
from scanner.license_checker import LicenseResult, check_license
from scanner.prioritizer import PrioritizedFinding, prioritize_findings
from scanner.test_checker import TestDetectionResult, detect_tests
from scanner.xray_analyzer import XRayResult, analyze_xray
from utils.file_utils import (
    DEFAULT_EXCLUDED_DIRS,
    FileEntry,
    ScanProblem,
    traverse_directory,
)
from utils.github_handler import fetch_github_repository
from utils.validators import validate_local_folder, validate_threshold_mib


ProgressCallback = Callable[[str, str], None]


@dataclass(frozen=True)
class ScanMetadata:
    """Metadata describing the target, scope, exclusions, and timing of a scan."""

    repository_name: str
    source_kind: str  # "local" or "github"
    target: str
    scanned_at_utc: str
    threshold_mib: float
    branch: str | None
    repo_url: str | None
    folders_opened: int
    total_entries: int
    excluded_dir_rules: tuple[str, ...]
    excluded_paths: tuple[Path, ...]
    skipped_links: tuple[Path, ...]
    skipped_special: tuple[Path, ...]
    read_problems: tuple[ScanProblem, ...]
    truncated: bool
    truncation_reason: str | None


@dataclass(frozen=True)
class RepositoryScanResult:
    """Complete aggregated result from running all repository health checks."""

    metadata: ScanMetadata
    documentation: DocumentationResult
    license: LicenseResult
    gitignore: GitignoreResult
    large_files: LargeFileResult
    env_detection: EnvDetectionResult
    git_tracking: GitTrackingResult
    tests: TestDetectionResult
    xray: XRayResult
    cleanup_suggestions: tuple[CleanupSuggestion, ...]
    findings: tuple[PrioritizedFinding, ...]

    @property
    def checks_passed(self) -> int:
        passed = 0
        if self.documentation.present and not self.documentation.is_empty:
            passed += 1
        if self.license.present and not self.license.is_empty:
            passed += 1
        if self.gitignore.present and not self.gitignore.is_empty:
            passed += 1
        if not self.large_files.oversized:
            passed += 1
        if not self.env_detection.sensitive_paths and not self.git_tracking.committed_only:
            passed += 1
        if self.tests.has_tests:
            passed += 1
        return passed

    @property
    def total_core_checks(self) -> int:
        return 6

    def count_by_severity(self, severity: str) -> int:
        return sum(1 for f in self.findings if f.severity == severity)


def _emit(callback: ProgressCallback | None, step: str, label: str) -> None:
    if callback is not None:
        callback(step, label)


def _run_analysis(
    *,
    entries: list[FileEntry],
    metadata: ScanMetadata,
    local_root: Path | None,
    remote_branch: str | None,
    progress_callback: ProgressCallback | None,
    readme_text: str | None = None,
    gitignore_text: str | None = None,
    is_snapshot: bool = False,
) -> RepositoryScanResult:
    files = [entry for entry in entries if not entry.directory]

    documentation = check_documentation(files, local_root=local_root, readme_text=readme_text)
    _emit(progress_callback, "documentation", "Documentation checked")

    license_result = check_license(files)
    _emit(progress_callback, "license", "Licence checked")

    gitignore = check_gitignore(files, local_root=local_root, gitignore_text=gitignore_text)
    _emit(progress_callback, "gitignore", ".gitignore checked")

    large_files = detect_large_files(files, threshold_mib=metadata.threshold_mib)
    _emit(progress_callback, "large_files", "Large files checked")

    env_detection = detect_env_files(files)
    _emit(progress_callback, "env_files", "Environment paths checked")

    if local_root is not None:
        git_tracking = check_git_tracking_local(local_root, env_detection.sensitive_paths)
    elif is_snapshot:
        git_tracking = check_git_tracking_snapshot(env_detection.sensitive_paths)
    else:
        git_tracking = check_git_tracking_remote(
            env_detection.sensitive_paths,
            branch=remote_branch or "HEAD",
        )
    _emit(progress_callback, "git_tracking", "Git tracking checked")

    tests = detect_tests(entries, local_root=local_root)
    _emit(progress_callback, "tests", "Test availability checked")

    xray = analyze_xray(metadata.repository_name, entries, tests)
    _emit(progress_callback, "xray", "Repo X-Ray structure mapped")

    cleanup_suggestions = suggest_cleanups(files, large_files, metadata.excluded_paths)
    _emit(progress_callback, "cleanup", "Cleanup suggestions checked")

    findings = prioritize_findings(
        source_kind=metadata.source_kind,
        documentation=documentation,
        license_result=license_result,
        gitignore=gitignore,
        large_files=large_files,
        env_detection=env_detection,
        git_tracking=git_tracking,
        tests=tests,
        problems=metadata.read_problems,
        truncated=metadata.truncated,
        truncation_reason=metadata.truncation_reason,
    )
    _emit(progress_callback, "prioritize", "Findings prioritized")

    return RepositoryScanResult(
        metadata=metadata,
        documentation=documentation,
        license=license_result,
        gitignore=gitignore,
        large_files=large_files,
        env_detection=env_detection,
        git_tracking=git_tracking,
        tests=tests,
        xray=xray,
        cleanup_suggestions=cleanup_suggestions,
        findings=findings,
    )


def scan_local_repository(
    folder_path: str | Path,
    threshold_mib: float = 1.0,
    excluded_dirs: frozenset[str] = DEFAULT_EXCLUDED_DIRS,
    progress_callback: ProgressCallback | None = None,
) -> RepositoryScanResult:
    """Validate and scan a local repository or project folder."""
    validated_threshold = validate_threshold_mib(threshold_mib)
    root = validate_local_folder(folder_path)
    _emit(progress_callback, "connect", "Local folder validated")

    traversed = traverse_directory(root, excluded_dirs=excluded_dirs)
    _emit(progress_callback, "tree", "File structure collected")

    repo_name = root.name or root.as_posix()
    metadata = ScanMetadata(
        repository_name=repo_name,
        source_kind="local",
        target=root.as_posix(),
        scanned_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        threshold_mib=validated_threshold,
        branch=None,
        repo_url=None,
        folders_opened=traversed.folders_read,
        total_entries=len(traversed.entries),
        excluded_dir_rules=tuple(sorted(excluded_dirs, key=str.casefold)),
        excluded_paths=tuple(traversed.ignored_folders),
        skipped_links=tuple(traversed.skipped_links),
        skipped_special=tuple(traversed.skipped_special),
        read_problems=tuple(traversed.problems),
        truncated=traversed.truncated,
        truncation_reason=traversed.truncation_reason,
    )

    return _run_analysis(
        entries=traversed.entries,
        metadata=metadata,
        local_root=root,
        remote_branch=None,
        progress_callback=progress_callback,
    )


def scan_github_repository(
    github_url: str,
    threshold_mib: float = 1.0,
    token: str | None = None,
    excluded_dirs: frozenset[str] = DEFAULT_EXCLUDED_DIRS,
    progress_callback: ProgressCallback | None = None,
) -> RepositoryScanResult:
    """Validate a GitHub repository URL, fetch its tree via REST API, and scan it."""
    validated_threshold = validate_threshold_mib(threshold_mib)
    repo_data = fetch_github_repository(
        github_url,
        token=token,
        excluded_dirs=excluded_dirs,
    )
    _emit(progress_callback, "connect", "GitHub repository connected")
    _emit(progress_callback, "tree", "File tree retrieved")

    metadata = ScanMetadata(
        repository_name=f"{repo_data.owner}/{repo_data.repo}",
        source_kind="github",
        target=repo_data.html_url,
        scanned_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        threshold_mib=validated_threshold,
        branch=repo_data.scanned_branch,
        repo_url=repo_data.html_url,
        folders_opened=sum(1 for e in repo_data.entries if e.directory) + 1,
        total_entries=len(repo_data.entries),
        excluded_dir_rules=tuple(sorted(excluded_dirs, key=str.casefold)),
        excluded_paths=tuple(repo_data.ignored_folders),
        skipped_links=(),
        skipped_special=(),
        read_problems=(),
        truncated=repo_data.truncated,
        truncation_reason=repo_data.truncation_reason,
    )

    return _run_analysis(
        entries=repo_data.entries,
        metadata=metadata,
        local_root=None,
        remote_branch=repo_data.scanned_branch,
        progress_callback=progress_callback,
    )


def scan_snapshot_repository(
    repository_name: str,
    raw_entries: list[dict],
    *,
    threshold_mib: float = 1.0,
    excluded_paths: list[str] | tuple[str, ...] = (),
    readme_text: str | None = None,
    gitignore_text: str | None = None,
    truncated: bool = False,
    truncation_reason: str | None = None,
    excluded_dirs: frozenset[str] = DEFAULT_EXCLUDED_DIRS,
    progress_callback: ProgressCallback | None = None,
) -> RepositoryScanResult:
    """Scan a browser-selected folder metadata snapshot without reading .env contents or executing code."""
    validated_threshold = validate_threshold_mib(threshold_mib)
    repo_label = (repository_name or "selected-folder").strip() or "selected-folder"
    _emit(progress_callback, "connect", "Folder snapshot received")

    if not isinstance(raw_entries, list):
        raise ValueError("Snapshot entries must be a list.")

    excluded_lookup = {d.casefold() for d in excluded_dirs}
    parsed_entries: list[FileEntry] = []
    seen_dirs: set[Path] = set()
    ignored_folders: list[Path] = []
    seen_ignored: set[str] = set()

    for item in excluded_paths or ():
        clean_ex = str(item).replace("\\", "/").strip("/")
        if clean_ex and clean_ex not in seen_ignored:
            seen_ignored.add(clean_ex)
            ignored_folders.append(Path(clean_ex))

    for item in raw_entries[:15000]:
        if not isinstance(item, dict):
            continue
        raw_rel = str(item.get("path", "")).replace("\\", "/").strip("/")
        if not raw_rel or raw_rel == ".":
            continue
        parts = [p for p in raw_rel.split("/") if p and p != "."]
        if not parts or any(p == ".." for p in parts):
            continue

        # Enforce default directory exclusions safely on snapshot entries
        excluded_at = next((idx for idx, p in enumerate(parts[:-1]) if p.casefold() in excluded_lookup), None)
        if excluded_at is not None:
            ex_path = "/".join(parts[: excluded_at + 1])
            if ex_path not in seen_ignored:
                seen_ignored.add(ex_path)
                ignored_folders.append(Path(ex_path))
            continue

        is_dir = bool(item.get("directory", False))
        try:
            size_bytes = max(0, int(item.get("size_bytes", 0) or 0))
        except (TypeError, ValueError):
            size_bytes = 0

        rel_path = Path(*parts)
        for parent in reversed(rel_path.parents):
            if parent != Path(".") and parent not in seen_dirs:
                seen_dirs.add(parent)
                parsed_entries.append(FileEntry(relative=parent, length=0, directory=True))

        if is_dir:
            if rel_path not in seen_dirs:
                seen_dirs.add(rel_path)
                parsed_entries.append(FileEntry(relative=rel_path, length=0, directory=True))
        else:
            parsed_entries.append(FileEntry(relative=rel_path, length=size_bytes, directory=False))

    _emit(progress_callback, "tree", "File structure collected")

    metadata = ScanMetadata(
        repository_name=repo_label,
        source_kind="local",
        target=f"browser-folder://{repo_label}",
        scanned_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        threshold_mib=validated_threshold,
        branch=None,
        repo_url=None,
        folders_opened=len(seen_dirs) + 1,
        total_entries=len(parsed_entries),
        excluded_dir_rules=tuple(sorted(excluded_dirs, key=str.casefold)),
        excluded_paths=tuple(ignored_folders),
        skipped_links=(),
        skipped_special=(),
        read_problems=(),
        truncated=bool(truncated) or len(raw_entries) > 15000,
        truncation_reason=truncation_reason or ("Browser snapshot capped at 15,000 entries." if len(raw_entries) > 15000 else None),
    )

    return _run_analysis(
        entries=parsed_entries,
        metadata=metadata,
        local_root=None,
        remote_branch=None,
        progress_callback=progress_callback,
        readme_text=readme_text if isinstance(readme_text, str) else None,
        gitignore_text=gitignore_text if isinstance(gitignore_text, str) else None,
        is_snapshot=True,
    )
