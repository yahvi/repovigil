""".env path detector (inspects paths only; never reads .env contents)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from utils.file_utils import FileEntry, path_order


TEMPLATE_ENV_NAMES = frozenset(
    {
        ".env.example",
        ".env.sample",
        ".env.template",
        ".env.dist",
        ".env.defaults",
    }
)


def is_sensitive_env_path(path: Path) -> bool:
    """
    Return True for .env and .env.* configuration paths, excluding known template files.
    """
    name = path.name.casefold()
    if name in TEMPLATE_ENV_NAMES:
        return False
    return name == ".env" or name.startswith(".env.")


def is_template_env_path(path: Path) -> bool:
    """Return True if path is a recognized placeholder template such as .env.example."""
    return path.name.casefold() in TEMPLATE_ENV_NAMES


@dataclass(frozen=True)
class EnvDetectionResult:
    """Detected environment configuration paths and template files."""

    sensitive_paths: tuple[Path, ...]
    template_paths: tuple[Path, ...]


def detect_env_files(files: list[FileEntry]) -> EnvDetectionResult:
    """
    Detect .env and .env.* paths from scanned file metadata without opening or reading them.
    """
    sensitive = sorted(
        (item.relative for item in files if is_sensitive_env_path(item.relative)),
        key=path_order,
    )
    templates = sorted(
        (item.relative for item in files if is_template_env_path(item.relative)),
        key=path_order,
    )
    return EnvDetectionResult(
        sensitive_paths=tuple(sensitive),
        template_paths=tuple(templates),
    )
