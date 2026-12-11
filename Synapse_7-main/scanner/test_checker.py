"""Test file and test configuration presence detector."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from utils.file_utils import FileEntry, path_order, safe_read_text


TEST_DIR_NAMES = frozenset({"tests", "test", "__tests__", "spec", "specs"})
TEST_CONFIG_NAMES = frozenset(
    {
        "pytest.ini",
        "tox.ini",
        "conftest.py",
        ".coveragerc",
        "jest.config.js",
        "jest.config.ts",
        "jest.config.mjs",
        "vitest.config.js",
        "vitest.config.ts",
        "phpunit.xml",
    }
)


@dataclass(frozen=True)
class TestDetectionResult:
    """Summary of detected test directories, test files, and test configuration."""

    has_tests: bool
    test_directories: tuple[Path, ...]
    test_files: tuple[Path, ...]
    config_files: tuple[Path, ...]
    detected_frameworks: tuple[str, ...]

    @property
    def status(self) -> str:
        return "Detected" if self.has_tests else "Not detected"


def _is_test_filename(name: str) -> bool:
    lowered = name.casefold()
    if lowered.endswith(".py"):
        return lowered.startswith("test_") or lowered.endswith("_test.py") or lowered == "tests.py"
    for suffix in (".test.js", ".test.ts", ".test.jsx", ".test.tsx", ".spec.js", ".spec.ts", ".spec.jsx", ".spec.tsx"):
        if lowered.endswith(suffix):
            return True
    if lowered.endswith("_test.go") or lowered.endswith("test.java") or lowered.endswith("tests.java"):
        return True
    return False


def detect_tests(
    entries: list[FileEntry],
    local_root: Path | None = None,
) -> TestDetectionResult:
    """
    Detect test directories, test files, and test framework configurations.

    Checks file presence only — does not execute tests or claim tests pass.
    """
    test_dirs: set[Path] = set()
    test_files: list[Path] = []
    config_files: list[Path] = []
    frameworks: set[str] = set()

    for entry in entries:
        if entry.directory:
            if entry.relative.name.casefold() in TEST_DIR_NAMES:
                test_dirs.add(entry.relative)
            continue

        rel = entry.relative
        name_cf = rel.name.casefold()

        for idx, part in enumerate(rel.parts[:-1]):
            if part.casefold() in TEST_DIR_NAMES:
                test_dirs.add(Path(*rel.parts[: idx + 1]))

        if _is_test_filename(rel.name):
            test_files.append(rel)

        if name_cf in TEST_CONFIG_NAMES:
            config_files.append(rel)
            if name_cf in {"pytest.ini", "conftest.py"}:
                frameworks.add("pytest")
            elif name_cf == "tox.ini":
                frameworks.add("tox")
            elif name_cf.startswith("jest.config"):
                frameworks.add("jest")
            elif name_cf.startswith("vitest.config"):
                frameworks.add("vitest")
            elif name_cf == "phpunit.xml":
                frameworks.add("phpunit")

        if local_root is not None and name_cf == "pyproject.toml":
            text = safe_read_text(local_root / rel)
            if text and re.search(r"(?im)^\[tool\.pytest", text):
                config_files.append(rel)
                frameworks.add("pytest")
        elif local_root is not None and rel.suffix.casefold() == ".py" and _is_test_filename(rel.name):
            text = safe_read_text(local_root / rel, max_bytes=8192)
            if text:
                if "import unittest" in text or "from unittest" in text:
                    frameworks.add("unittest")
                if "import pytest" in text or "from pytest" in text:
                    frameworks.add("pytest")

    test_files_sorted = tuple(sorted(set(test_files), key=path_order))
    config_sorted = tuple(sorted(set(config_files), key=path_order))
    dirs_sorted = tuple(sorted(test_dirs, key=path_order))
    has_tests = bool(test_files_sorted or dirs_sorted or config_sorted)

    return TestDetectionResult(
        has_tests=has_tests,
        test_directories=dirs_sorted,
        test_files=test_files_sorted,
        config_files=config_sorted,
        detected_frameworks=tuple(sorted(frameworks)),
    )
