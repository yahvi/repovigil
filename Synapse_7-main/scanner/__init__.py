"""Modular repository health scanner package."""

from scanner.cleanup_advisor import CleanupSuggestion, suggest_cleanups
from scanner.documentation_checker import DocumentationResult, check_documentation
from scanner.env_detector import EnvDetectionResult, detect_env_files, is_sensitive_env_path
from scanner.git_tracking_checker import (
    GitTrackingResult,
    check_git_tracking_local,
    check_git_tracking_remote,
    check_git_tracking_snapshot,
)
from scanner.gitignore_checker import GitignoreResult, check_gitignore
from scanner.large_file_detector import LargeFileItem, LargeFileResult, ONE_MIB, detect_large_files
from scanner.license_checker import LicenseResult, check_license
from scanner.prioritizer import (
    PrioritizedFinding,
    SEVERITY_ORDER,
    classify_finding_severity,
    prioritize_findings,
)
from scanner.repository_scanner import (
    RepositoryScanResult,
    ScanMetadata,
    scan_github_repository,
    scan_local_repository,
    scan_snapshot_repository,
)
from scanner.test_checker import TestDetectionResult, detect_tests
from scanner.xray_analyzer import XRayResult, analyze_xray

__all__ = [
    "CleanupSuggestion",
    "DocumentationResult",
    "EnvDetectionResult",
    "GitTrackingResult",
    "GitignoreResult",
    "LargeFileItem",
    "LargeFileResult",
    "LicenseResult",
    "ONE_MIB",
    "PrioritizedFinding",
    "RepositoryScanResult",
    "SEVERITY_ORDER",
    "ScanMetadata",
    "TestDetectionResult",
    "XRayResult",
    "analyze_xray",
    "check_documentation",
    "check_git_tracking_local",
    "check_git_tracking_remote",
    "check_git_tracking_snapshot",
    "check_gitignore",
    "check_license",
    "classify_finding_severity",
    "detect_env_files",
    "detect_large_files",
    "detect_tests",
    "is_sensitive_env_path",
    "prioritize_findings",
    "suggest_cleanups",
    "scan_github_repository",
    "scan_local_repository",
    "scan_snapshot_repository",
]
