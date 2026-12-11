"""GitHub REST API client for metadata and tree-based repository scanning."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import requests

from utils.file_utils import DEFAULT_EXCLUDED_DIRS, FileEntry, path_order
from utils.validators import parse_github_url


class GitHubApiError(RuntimeError):
    """Raised when a GitHub repository cannot be retrieved or scanned."""


@dataclass(frozen=True)
class GitHubRepoData:
    """Structured metadata and file tree retrieved from the GitHub REST API."""

    owner: str
    repo: str
    html_url: str
    default_branch: str
    scanned_branch: str
    description: str | None
    is_private: bool
    stargazers_count: int
    entries: list[FileEntry] = field(default_factory=list)
    ignored_folders: list[Path] = field(default_factory=list)
    tracked_paths: tuple[Path, ...] = ()
    truncated: bool = False
    truncation_reason: str | None = None


def _build_headers(token: str | None = None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "RepoHealthChecker/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    resolved_token = (token or os.environ.get("GITHUB_TOKEN") or "").strip()
    if resolved_token:
        headers["Authorization"] = f"Bearer {resolved_token}"
    return headers


def _handle_error_response(response: requests.Response, owner: str, repo: str) -> None:
    status = response.status_code
    if status == 404:
        raise GitHubApiError(
            f"GitHub repository '{owner}/{repo}' was not found or is private. "
            "Check the URL or provide a valid access token for private repositories."
        )
    if status == 401:
        raise GitHubApiError("GitHub authentication failed. Check the provided token.")
    if status == 403:
        remaining = response.headers.get("X-GitHub-Remaining") or response.headers.get(
            "X-RateLimit-Remaining"
        )
        if remaining == "0":
            raise GitHubApiError(
                "GitHub API rate limit exceeded. Wait a few minutes or provide a GitHub token."
            )
        raise GitHubApiError(
            f"Access forbidden for '{owner}/{repo}'. It may be private or rate-limited."
        )
    if status == 409:
        raise GitHubApiError(
            f"GitHub repository '{owner}/{repo}' is empty (no commits or files yet)."
        )
    if status >= 400:
        raise GitHubApiError(
            f"GitHub API returned HTTP {status} for '{owner}/{repo}'."
        )


def fetch_github_repository(
    url_or_slug: str,
    token: str | None = None,
    timeout: float = 15.0,
    excluded_dirs: frozenset[str] = DEFAULT_EXCLUDED_DIRS,
    session: requests.Session | None = None,
) -> GitHubRepoData:
    """
    Retrieve repository metadata and recursive file tree from GitHub REST API.

    Never downloads or executes repository code; inspects tree paths and blob sizes only.
    """
    owner, repo, requested_branch = parse_github_url(url_or_slug)
    headers = _build_headers(token)
    client = session or requests.Session()
    owns_session = session is None

    try:
        repo_url = f"https://api.github.com/repos/{owner}/{repo}"
        try:
            meta_resp = client.get(repo_url, headers=headers, timeout=timeout)
        except requests.Timeout as exc:
            raise GitHubApiError("Timed out while contacting the GitHub API.") from exc
        except requests.RequestException as exc:
            raise GitHubApiError(f"Network error contacting GitHub API: {exc}") from exc

        _handle_error_response(meta_resp, owner, repo)
        meta = meta_resp.json()

        default_branch = meta.get("default_branch") or "main"
        branch = requested_branch or default_branch
        if meta.get("size") == 0 and requested_branch is None:
            # Verify tree anyway in case GitHub reports size 0 for tiny repos,
            # while catching 409 empty repository cleanly below.
            pass

        tree_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}"
        try:
            tree_resp = client.get(
                tree_url,
                headers=headers,
                params={"recursive": "1"},
                timeout=timeout,
            )
        except requests.Timeout as exc:
            raise GitHubApiError("Timed out while retrieving the GitHub file tree.") from exc
        except requests.RequestException as exc:
            raise GitHubApiError(f"Network error retrieving repository tree: {exc}") from exc

        if tree_resp.status_code == 404 and requested_branch:
            raise GitHubApiError(
                f"Branch '{requested_branch}' was not found in '{owner}/{repo}'."
            )
        _handle_error_response(tree_resp, owner, repo)
        tree_payload = tree_resp.json()

        raw_tree = tree_payload.get("tree") or []
        if not raw_tree:
            raise GitHubApiError(
                f"GitHub repository '{owner}/{repo}' contains no files on branch '{branch}'."
            )

        excluded_casefold = {name.casefold() for name in excluded_dirs}
        entries: list[FileEntry] = []
        ignored_seen: set[Path] = set()
        tracked_paths: list[Path] = []

        for node in raw_tree:
            node_path_str = node.get("path", "")
            node_type = node.get("type", "")
            if not node_path_str:
                continue
            posix_parts = PurePosixPath(node_path_str).parts
            if not posix_parts:
                continue
            rel_path = Path(*posix_parts)

            if node_type == "blob":
                tracked_paths.append(rel_path)

            # Record top-most excluded folder if any segment matches excluded_dirs.
            excluded_index = None
            for idx, part in enumerate(posix_parts):
                # Do not treat the file basename itself as an excluded directory unless node_type == "tree"
                if idx == len(posix_parts) - 1 and node_type == "blob":
                    continue
                if part.casefold() in excluded_casefold:
                    excluded_index = idx
                    break

            if excluded_index is not None:
                ignored_seen.add(Path(*posix_parts[: excluded_index + 1]))
                continue

            if node_type == "blob":
                size = int(node.get("size") or 0)
                entries.append(FileEntry(rel_path, size, directory=False))
            elif node_type == "tree":
                entries.append(FileEntry(rel_path, 0, directory=True))

        entries.sort(key=lambda item: path_order(item.relative))
        ignored_folders = sorted(ignored_seen, key=path_order)
        tracked_sorted = tuple(sorted(tracked_paths, key=path_order))
        truncated = bool(tree_payload.get("truncated", False))
        truncation_reason = (
            "GitHub API returned a truncated tree because the repository is very large."
            if truncated
            else None
        )

        return GitHubRepoData(
            owner=(meta.get("owner") or {}).get("login") or owner,
            repo=meta.get("name") or repo,
            html_url=meta.get("html_url") or f"https://github.com/{owner}/{repo}",
            default_branch=default_branch,
            scanned_branch=branch,
            description=meta.get("description"),
            is_private=bool(meta.get("private", False)),
            stargazers_count=int(meta.get("stargazers_count") or 0),
            entries=entries,
            ignored_folders=ignored_folders,
            tracked_paths=tracked_sorted,
            truncated=truncated,
            truncation_reason=truncation_reason,
        )
    finally:
        if owns_session:
            client.close()
