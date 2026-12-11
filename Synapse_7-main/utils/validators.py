"""Input validation helpers for local paths, GitHub URLs, and scan settings."""

from __future__ import annotations

import math
import os
import re
from pathlib import Path
from urllib.parse import urlparse


class ValidationError(ValueError):
    """Raised when user-supplied scan parameters are invalid."""


_GITHUB_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")


def validate_local_folder(folder_input: str | Path) -> Path:
    """Validate that a local folder path exists, is a directory, and is listable."""
    raw = os.fspath(folder_input).strip() if isinstance(folder_input, (str, Path)) else ""
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {'"', "'"}:
        raw = raw[1:-1].strip()
    if not raw:
        raise ValidationError("Please provide a local folder path.")

    candidate = Path(raw).expanduser()
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise ValidationError(f"Folder not found: {raw}") from exc
    except (OSError, RuntimeError) as exc:
        raise ValidationError(f"Cannot access folder '{raw}': {exc}") from exc

    if not resolved.is_dir():
        raise ValidationError(f"Expected a directory, but got a file: {raw}")

    try:
        with os.scandir(resolved) as it:
            next(it, None)
    except PermissionError as exc:
        raise ValidationError(f"Permission denied when reading folder '{raw}'.") from exc
    except OSError as exc:
        raise ValidationError(f"Cannot read folder '{raw}': {exc}") from exc

    return resolved


def parse_github_url(url_input: str) -> tuple[str, str, str | None]:
    """
    Validate and extract (owner, repo, optional_branch) from a GitHub URL or slug.

    Accepts:
    - https://github.com/owner/repo
    - https://github.com/owner/repo.git
    - https://github.com/owner/repo/tree/branch
    - github.com/owner/repo
    - owner/repo
    """
    raw = (url_input or "").strip()
    if not raw:
        raise ValidationError("Please enter a GitHub repository URL (e.g., https://github.com/owner/repo).")

    if "://" not in raw:
        if raw.lower().startswith("github.com/"):
            raw = f"https://{raw}"
        elif "/" in raw and not raw.startswith("/") and " " not in raw and ":" not in raw:
            parts = [part for part in raw.strip("/").split("/") if part]
            if len(parts) == 2:
                raw = f"https://github.com/{parts[0]}/{parts[1]}"

    parsed = urlparse(raw)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValidationError(
            "Unsupported URL scheme. Enter an https://github.com/<owner>/<repo> URL."
        )

    host = (parsed.hostname or "").lower()
    if host not in {"github.com", "www.github.com"}:
        raise ValidationError(
            f"Unsupported host '{host or 'unknown'}'. Only github.com repository URLs are supported."
        )

    segments = [seg for seg in parsed.path.split("/") if seg]
    if len(segments) < 2:
        raise ValidationError(
            "Incomplete GitHub URL. Expected format: https://github.com/<owner>/<repo>"
        )

    owner = segments[0]
    repo = segments[1]
    if repo.endswith(".git"):
        repo = repo[:-4]

    if not owner or not repo:
        raise ValidationError(
            "Incomplete GitHub URL. Expected format: https://github.com/<owner>/<repo>"
        )

    if not _OWNER_RE.match(owner) or not _GITHUB_SEGMENT_RE.match(repo) or repo in {".", ".."}:
        raise ValidationError(
            f"Invalid GitHub owner or repository name in URL: '{owner}/{repo}'."
        )

    branch: str | None = None
    if len(segments) >= 4 and segments[2] == "tree":
        branch = "/".join(segments[3:])
    elif len(segments) > 2:
        # Support URLs like /owner/repo/blob/... by rejecting obvious non-repo-root links gently or ignoring trailing /
        if segments[2] not in {"tree"}:
            raise ValidationError(
                "Please provide the main repository URL (https://github.com/<owner>/<repo>) "
                "or a branch URL (/tree/<branch>)."
            )

    return owner, repo, branch


def validate_threshold_mib(threshold: float | int | str) -> float:
    """Validate that the large-file threshold in MiB is a positive finite number."""
    try:
        value = float(threshold)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Large-file threshold must be a numeric value in MiB.") from exc

    if not math.isfinite(value) or value <= 0:
        raise ValidationError("Large-file threshold must be greater than 0 MiB.")
    if value > 10240:
        raise ValidationError("Large-file threshold cannot exceed 10,240 MiB.")
    return value
