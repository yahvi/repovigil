"""Rule-based finding prioritization engine."""

from __future__ import annotations

from dataclasses import dataclass

from scanner.documentation_checker import DocumentationResult
from scanner.env_detector import EnvDetectionResult
from scanner.git_tracking_checker import GitTrackingResult
from scanner.gitignore_checker import GitignoreResult
from scanner.large_file_detector import LargeFileResult
from scanner.license_checker import LicenseResult
from scanner.test_checker import TestDetectionResult
from utils.file_utils import ScanProblem, format_bytes


SEVERITY_ORDER = {
    "Critical": 0,
    "High": 1,
    "Medium": 2,
    "Low": 3,
    "Info": 4,
}


@dataclass(frozen=True)
class PrioritizedFinding:
    """Structured repository health finding with severity, evidence, and recommendation."""

    id: str
    type: str
    title: str
    severity: str
    paths: tuple[str, ...]
    reason: str
    evidence: str
    recommendation: str

    @property
    def severity_rank(self) -> int:
        return SEVERITY_ORDER.get(self.severity, 99)


def classify_finding_severity(finding_type: str) -> str:
    """Map a finding type identifier to its prioritized severity classification."""
    mapping = {
        "tracked_env": "Critical",
        "committed_env": "Critical",
        "env_file": "High",
        "large_file": "High",
        "missing_readme": "Medium",
        "empty_readme": "Medium",
        "missing_gitignore": "Medium",
        "empty_gitignore": "Medium",
        "env_not_ignored": "Medium",
        "incomplete_scan": "Medium",
        "scan_problem": "Medium",
        "missing_license": "Low",
        "empty_license": "Low",
        "missing_tests": "Low",
        "empty_file": "Low",
        "env_template_only": "Info",
        "repository_overview": "Info",
    }
    return mapping.get(finding_type, "Info")


def prioritize_findings(
    *,
    source_kind: str,
    documentation: DocumentationResult,
    license_result: LicenseResult,
    gitignore: GitignoreResult,
    large_files: LargeFileResult,
    env_detection: EnvDetectionResult,
    git_tracking: GitTrackingResult,
    tests: TestDetectionResult,
    problems: tuple[ScanProblem, ...],
    truncated: bool,
    truncation_reason: str | None,
) -> tuple[PrioritizedFinding, ...]:
    """
    Evaluate all module results, generate structured findings, and sort by severity.
    """
    findings: list[PrioritizedFinding] = []

    # 1. Tracked or committed .env paths (Critical)
    if git_tracking.tracked_and_on_disk:
        paths = tuple(p.as_posix() for p in git_tracking.tracked_and_on_disk)
        evidence_source = (
            "Path(s) appear in the scanned GitHub branch file tree."
            if source_kind == "github"
            else f"Path(s) appear in {git_tracking.git_state_checked}. File contents were not read."
        )
        findings.append(
            PrioritizedFinding(
                id="tracked_env",
                type="tracked_env",
                title="Tracked environment configuration file (.env)",
                severity=classify_finding_severity("tracked_env"),
                paths=paths,
                reason=(
                    "One or more environment configuration paths are tracked in version control. "
                    "If real credentials were committed, they may be exposed to anyone with repository access."
                ),
                evidence=f"{evidence_source} Detected: {', '.join(paths)}",
                recommendation=(
                    "Inspect whether the file contains real secrets, rotate any exposed credentials immediately, "
                    "remove the path from Git tracking (`git rm --cached <path>`), and add it to `.gitignore`."
                ),
            )
        )

    if git_tracking.committed_only:
        paths = tuple(p.as_posix() for p in git_tracking.committed_only)
        findings.append(
            PrioritizedFinding(
                id="committed_env",
                type="committed_env",
                title="Environment file still present in Git history/index",
                severity=classify_finding_severity("committed_env"),
                paths=paths,
                reason=(
                    "An environment path is absent from the working tree on disk but still appears "
                    "in Git's tracked HEAD or index."
                ),
                evidence=f"Found in {git_tracking.git_state_checked}: {', '.join(paths)}",
                recommendation=(
                    "Verify whether secrets were previously committed, rotate any exposed credentials, "
                    "and purge or untrack the path if still staged."
                ),
            )
        )

    # 2. Local untracked .env paths (High)
    if git_tracking.on_disk_only:
        paths = tuple(p.as_posix() for p in git_tracking.on_disk_only)
        if git_tracking.available:
            evidence = (
                f"Detected on disk but not found in {git_tracking.git_state_checked}. "
                "File contents were not read."
            )
        else:
            evidence = (
                "Detected on disk; Git tracking status could not be checked "
                f"({git_tracking.note or 'no Git metadata'}). File contents were not read."
            )
        findings.append(
            PrioritizedFinding(
                id="env_file",
                type="env_file",
                title="Local environment configuration file detected",
                severity=classify_finding_severity("env_file"),
                paths=paths,
                reason=(
                    "Environment configuration files exist in the project directory. "
                    "Even when untracked today, they can be accidentally staged or zipped if not ignored."
                ),
                evidence=f"{evidence} Paths: {', '.join(paths)}",
                recommendation=(
                    "Confirm these files stay untracked, verify `.gitignore` excludes `.env` and `.env.*`, "
                    "and provide a placeholder `.env.example` instead when sharing."
                ),
            )
        )

    # 3. Large files exceeding threshold (High)
    if large_files.oversized:
        paths = tuple(item.relative_path for item in large_files.oversized)
        details = ", ".join(
            f"{item.relative_path} ({format_bytes(item.size_bytes)})"
            for item in large_files.oversized[:5]
        )
        extra = (
            f" (+{len(large_files.oversized) - 5} more)"
            if len(large_files.oversized) > 5
            else ""
        )
        findings.append(
            PrioritizedFinding(
                id="large_file",
                type="large_file",
                title=f"Oversized file(s) over {large_files.threshold_mib:g} MiB",
                severity=classify_finding_severity("large_file"),
                paths=paths,
                reason=(
                    "Large binaries, datasets, or archives inflate repository size and slow down cloning and reviews."
                ),
                evidence=f"{len(large_files.oversized)} file(s) exceed {large_files.threshold_mib:g} MiB: {details}{extra}",
                recommendation=(
                    "Review whether these large assets are necessary in source control; consider removing build "
                    "archives/backups or using Git LFS / external storage for datasets."
                ),
            )
        )

    # 4. Documentation (Medium)
    if not documentation.present:
        nested_note = (
            f" Note: nested README found at {', '.join(p.as_posix() for p in documentation.nested_readmes)}."
            if documentation.nested_readmes
            else ""
        )
        findings.append(
            PrioritizedFinding(
                id="missing_readme",
                type="missing_readme",
                title="Missing root README documentation",
                severity=classify_finding_severity("missing_readme"),
                paths=(),
                reason=(
                    "No README file was found at the repository root, making setup, purpose, and usage harder to understand."
                ),
                evidence=f"Checked root directory for README/README.md/README.rst/README.txt.{nested_note}",
                recommendation=(
                    "Add a root `README.md` covering the project overview, installation steps, and usage instructions."
                ),
            )
        )
    elif documentation.is_empty:
        path_str = documentation.path.as_posix() if documentation.path else "README"
        findings.append(
            PrioritizedFinding(
                id="empty_readme",
                type="empty_readme",
                title="README file is empty",
                severity=classify_finding_severity("empty_readme"),
                paths=(path_str,),
                reason="A README file exists at the repository root but contains 0 bytes.",
                evidence=f"{path_str} has size 0 bytes.",
                recommendation="Populate the README with project description, setup steps, and usage examples.",
            )
        )

    # 5. .gitignore checks (Medium)
    if not gitignore.present:
        nested_note = (
            f" Nested .gitignore found at {', '.join(p.as_posix() for p in gitignore.nested_gitignores)}."
            if gitignore.nested_gitignores
            else ""
        )
        findings.append(
            PrioritizedFinding(
                id="missing_gitignore",
                type="missing_gitignore",
                title="Missing root .gitignore file",
                severity=classify_finding_severity("missing_gitignore"),
                paths=(),
                reason=(
                    "Without a root `.gitignore`, temporary files, virtual environments, caches, and `.env` files "
                    "can easily be committed accidentally."
                ),
                evidence=f"No `.gitignore` file found at the repository root.{nested_note}",
                recommendation=(
                    "Add a `.gitignore` covering `.env`, `__pycache__/`, `.venv/`, `venv/`, `node_modules/`, and logs."
                ),
            )
        )
    elif gitignore.is_empty:
        findings.append(
            PrioritizedFinding(
                id="empty_gitignore",
                type="empty_gitignore",
                title="Root .gitignore file is empty",
                severity=classify_finding_severity("empty_gitignore"),
                paths=(".gitignore",),
                reason=(
                    "An empty `.gitignore` file does not exclude temporary files, caches, virtual environments, or `.env` files."
                ),
                evidence=".gitignore exists at the repository root with size 0 bytes.",
                recommendation=(
                    "Populate `.gitignore` with rules for `.env`, `__pycache__/`, `.venv/`, `venv/`, `node_modules/`, and logs."
                ),
            )
        )
    elif (
        gitignore.patterns_checked
        and gitignore.ignores_env is False
        and env_detection.sensitive_paths
    ):
        findings.append(
            PrioritizedFinding(
                id="env_not_ignored",
                type="env_not_ignored",
                title=".gitignore does not appear to exclude .env files",
                severity=classify_finding_severity("env_not_ignored"),
                paths=(".gitignore",),
                reason=(
                    "Sensitive `.env` paths were detected while the root `.gitignore` does not list a `.env` ignore rule."
                ),
                evidence="Root `.gitignore` was inspected and no `.env` pattern was matched.",
                recommendation="Add `.env` and `.env.*` (except `!.env.example`) to `.gitignore`.",
            )
        )

    # 6. Scan completeness & read problems (Medium)
    if truncated:
        findings.append(
            PrioritizedFinding(
                id="incomplete_scan",
                type="incomplete_scan",
                title="Incomplete scan coverage",
                severity=classify_finding_severity("incomplete_scan"),
                paths=(),
                reason="The repository scan hit a safety or API truncation limit before inspecting every entry.",
                evidence=truncation_reason or "Scan output was truncated.",
                recommendation=(
                    "Run a targeted local scan on subdirectories or review the excluded/truncated scope before signing off."
                ),
            )
        )

    if problems:
        problem_paths = tuple(p.relative.as_posix() for p in problems)
        findings.append(
            PrioritizedFinding(
                id="scan_problem",
                type="scan_problem",
                title=f"Filesystem read problems ({len(problems)})",
                severity=classify_finding_severity("scan_problem"),
                paths=problem_paths,
                reason="Some files or folders could not be read due to permissions or filesystem errors.",
                evidence="; ".join(
                    f"{p.relative.as_posix()}: {p.operation} ({p.reason})" for p in problems[:5]
                ),
                recommendation="Verify directory permissions and re-run the scan if those paths are relevant.",
            )
        )

    # 7. Licence checks (Low)
    if not license_result.present:
        findings.append(
            PrioritizedFinding(
                id="missing_license",
                type="missing_license",
                title="Missing root licence file",
                severity=classify_finding_severity("missing_license"),
                paths=(),
                reason=(
                    "No LICENSE or LICENCE file was found at the repository root. "
                    "Without an explicit licence, reuse permissions are unclear (this is not a legal compliance verdict)."
                ),
                evidence="Checked root directory case-insensitively for LICENSE/LICENCE variants.",
                recommendation="Add an appropriate open-source or course project LICENSE file if redistribution is intended.",
            )
        )
    elif license_result.is_empty:
        path_str = license_result.path.as_posix() if license_result.path else "LICENSE"
        findings.append(
            PrioritizedFinding(
                id="empty_license",
                type="empty_license",
                title="Licence file is empty",
                severity=classify_finding_severity("empty_license"),
                paths=(path_str,),
                reason="A licence file exists at the repository root but contains 0 bytes.",
                evidence=f"{path_str} has size 0 bytes.",
                recommendation="Add the intended licence text to the file.",
            )
        )

    # 8. Test presence (Low)
    if not tests.has_tests:
        findings.append(
            PrioritizedFinding(
                id="missing_tests",
                type="missing_tests",
                title="No automated test files detected",
                severity=classify_finding_severity("missing_tests"),
                paths=(),
                reason=(
                    "Automated test files or test directories were not detected. "
                    "(Presence check only; absence does not prove the software fails.)"
                ),
                evidence="Checked for tests/ directories, test_*.py / *_test.py / *.test.* files, and test configs.",
                recommendation="Consider adding unit or integration tests to verify core project behavior.",
            )
        )

    # 9. Empty regular files (Low)
    non_doc_empty = [
        item
        for item in large_files.empty_files
        if item.relative != documentation.path and item.relative != license_result.path
    ]
    if non_doc_empty:
        paths = tuple(item.relative.as_posix() for item in non_doc_empty)
        findings.append(
            PrioritizedFinding(
                id="empty_file",
                type="empty_file",
                title=f"Empty file(s) found ({len(non_doc_empty)})",
                severity=classify_finding_severity("empty_file"),
                paths=paths,
                reason="Zero-byte files may indicate unfinished placeholders or accidental file creation.",
                evidence=f"Empty files: {', '.join(paths[:5])}{'...' if len(paths) > 5 else ''}",
                recommendation="Confirm whether these zero-byte files are intentional (e.g., `__init__.py`) or should be populated/removed.",
            )
        )

    # 10. Info observations
    if env_detection.template_paths and not env_detection.sensitive_paths:
        paths = tuple(p.as_posix() for p in env_detection.template_paths)
        findings.append(
            PrioritizedFinding(
                id="env_template_only",
                type="env_template_only",
                title="Environment template file(s) present",
                severity=classify_finding_severity("env_template_only"),
                paths=paths,
                reason="Template files like `.env.example` are a good practice for documenting expected variables.",
                evidence=f"Detected template(s): {', '.join(paths)}. Not flagged as exposed secrets.",
                recommendation="Keep using placeholder values in template files and exclude real `.env` files.",
            )
        )

    findings.sort(
        key=lambda f: (
            f.severity_rank,
            f.type,
            f.paths[0].casefold() if f.paths else "",
        )
    )
    return tuple(findings)
