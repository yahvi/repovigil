"""Repository-aware context extraction reusing SYNAPSE PS-07 scanner and reports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from reports.report_generator import build_report_dict
from reports.review_note import generate_review_note
from scanner.repository_scanner import (
    RepositoryScanResult,
    scan_github_repository,
    scan_local_repository,
)
from utils import ValidationError

from .language_detector import DetectionResult

_EXTENSION_LANG_MAP: dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".jsx": "JavaScript",
    ".java": "Java",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".hpp": "C++",
    ".cc": "C++",
    ".cs": "C#",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".kt": "Kotlin",
    ".swift": "Swift",
    ".dart": "Dart",
    ".r": "R",
    ".m": "MATLAB",
    ".sql": "SQL",
    ".sh": "Bash",
    ".ps1": "PowerShell",
    ".html": "HTML5",
    ".css": "CSS3",
}

_SAFE_DEP_INSPECT_LIMIT_BYTES = 64 * 1024


def _walk_tree_files(node: dict[str, Any] | None, out: list[dict[str, Any]]) -> None:
    if not node:
        return
    if node.get("type") == "file":
        out.append(node)
        return
    for child in node.get("children") or []:
        _walk_tree_files(child, out)


def _detect_languages_and_configs(files: list[dict[str, Any]]) -> tuple[dict[str, int], list[str], list[str]]:
    lang_counts: dict[str, int] = {}
    config_files: list[str] = []
    framework_hints: list[str] = []

    for f in files:
        rel_path = str(f.get("path", ""))
        name = str(f.get("name", ""))
        lower = name.lower()
        ext = Path(name).suffix.lower()

        if ext in _EXTENSION_LANG_MAP and not lower.startswith(".env"):
            lang = _EXTENSION_LANG_MAP[ext]
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

        if f.get("category") == "Configuration" or lower in {
            "requirements.txt",
            "pyproject.toml",
            "package.json",
            "tsconfig.json",
            "dockerfile",
            "docker-compose.yml",
            "pom.xml",
            "build.gradle",
            "go.mod",
            "cargo.toml",
            "composer.json",
            "gemfile",
            "pubspec.yaml",
            ".gitignore",
            ".env.example",
        }:
            config_files.append(rel_path)

        if lower == "requirements.txt":
            framework_hints.append("Python requirements manifest")
        elif lower == "pyproject.toml":
            framework_hints.append("Python pyproject.toml")
        elif lower == "package.json":
            framework_hints.append("Node.js package.json")
        elif lower in {"pom.xml", "build.gradle"}:
            framework_hints.append("Java Maven/Gradle project")
        elif lower == "go.mod":
            framework_hints.append("Go modules")
        elif lower == "cargo.toml":
            framework_hints.append("Rust Cargo")
        elif lower == "pubspec.yaml":
            framework_hints.append("Dart / Flutter")
        elif lower == "dockerfile":
            framework_hints.append("Docker")

    sorted_langs = dict(sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0])))
    return sorted_langs, sorted(set(config_files))[:30], sorted(set(framework_hints))


def _safely_read_non_secret_dependencies(root_path: Path) -> list[str]:
    """Read safe manifest filenames only (never .env or arbitrary source files)."""
    hints: list[str] = []
    if not root_path.is_dir():
        return hints

    req_file = root_path / "requirements.txt"
    if req_file.is_file() and req_file.stat().st_size <= _SAFE_DEP_INSPECT_LIMIT_BYTES:
        try:
            text = req_file.read_text(encoding="utf-8", errors="replace")
            for raw_line in text.splitlines():
                line = raw_line.strip()
                if line and not line.startswith("#"):
                    pkg = line.split("==")[0].split(">=")[0].split("<=")[0].split("[")[0].strip()
                    if pkg:
                        hints.append(pkg)
        except OSError:
            pass

    pkg_json = root_path / "package.json"
    if pkg_json.is_file() and pkg_json.stat().st_size <= _SAFE_DEP_INSPECT_LIMIT_BYTES:
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
            for section in ("dependencies", "devDependencies"):
                deps = data.get(section)
                if isinstance(deps, dict):
                    hints.extend(str(k) for k in list(deps.keys())[:20])
        except (OSError, json.JSONDecodeError):
            pass

    return sorted(set(hints))[:30]


def build_repo_context_from_report(
    report_dict: dict[str, Any],
    *,
    local_root: Path | None = None,
) -> dict[str, Any]:
    """Normalize a PS-07 report dictionary into structured AI assistant context."""
    xray = report_dict.get("xray") or {}
    checks = report_dict.get("checks") or {}
    findings = report_dict.get("findings") or []
    cleanup = report_dict.get("cleanup_suggestions") or []
    summary = report_dict.get("summary") or {}
    review_note = report_dict.get("review_note") or {}

    files: list[dict[str, Any]] = []
    _walk_tree_files(xray.get("tree"), files)
    languages, config_files, framework_hints = _detect_languages_and_configs(files)
    dependencies = _safely_read_non_secret_dependencies(local_root) if local_root else []

    doc_info = checks.get("documentation") or {}
    lic_info = checks.get("license") or {}
    gi_info = checks.get("gitignore") or {}
    test_info = checks.get("tests") or {}
    git_info = checks.get("git_tracking") or {}
    env_info = checks.get("env_detection") or {}
    large_info = checks.get("large_files") or {}

    return {
        "repository": report_dict.get("repository", "unknown"),
        "source_kind": report_dict.get("source_kind", "local"),
        "target": report_dict.get("target", ""),
        "summary": {
            "files_scanned": summary.get("files_scanned", xray.get("total_files", 0)),
            "total_folders": xray.get("total_folders", 0),
            "total_size_human": summary.get("total_size_human", "0 B"),
            "checks_passed": summary.get("checks_passed", 0),
            "total_core_checks": summary.get("total_core_checks", 6),
            "critical_findings": summary.get("critical_findings", 0),
            "high_findings": summary.get("high_findings", 0),
            "medium_findings": summary.get("medium_findings", 0),
            "low_findings": summary.get("low_findings", 0),
        },
        "xray_categories": xray.get("categories") or {},
        "languages": languages,
        "framework_hints": framework_hints,
        "dependencies": dependencies,
        "config_files": config_files,
        "documentation": {
            "status": doc_info.get("status", "Unknown"),
            "path": doc_info.get("path"),
            "sections_found": doc_info.get("sections_found") or [],
        },
        "license": {
            "status": lic_info.get("status", "Unknown"),
            "path": lic_info.get("path"),
        },
        "gitignore": {
            "status": gi_info.get("status", "Unknown"),
            "ignores_env": bool(gi_info.get("ignores_env")),
            "patterns": gi_info.get("detected_patterns") or [],
        },
        "tests": {
            "status": test_info.get("status", "Missing"),
            "has_tests": bool(test_info.get("has_tests")),
            "test_files": test_info.get("test_files") or [],
            "detected_frameworks": test_info.get("detected_frameworks") or [],
        },
        "security_findings_meta": {
            "tracked_env_paths": git_info.get("tracked_and_on_disk") or [],
            "committed_env_paths": git_info.get("committed_only") or [],
            "local_env_paths": git_info.get("on_disk_only") or [],
            "template_paths": env_info.get("template_paths") or [],
            "env_contents_read": False,
        },
        "large_files": large_info.get("oversized") or [],
        "cleanup_candidates": cleanup[:15],
        "findings": findings[:25],
        "review_note": review_note,
        "sample_paths": [f.get("path") for f in files[:35]],
        "audit_disclaimer": (
            "Static metadata & path-based PS-07 health inspection only — not a full SAST/DAST "
            "or penetration audit. Repository code was not executed and .env contents were never read."
        ),
    }


def analyze_project_for_assistant(
    target: str,
    *,
    mode: str = "local",
    threshold_mib: float = 1.0,
    token: str | None = None,
) -> tuple[RepositoryScanResult, dict[str, Any], dict[str, Any]]:
    """Run existing SYNAPSE scanner + report builder and build assistant context."""
    cleaned = (target or "").strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    if not cleaned:
        raise ValidationError("Provide a local folder path or public GitHub URL to analyze.")

    local_root: Path | None = None
    if mode == "github" or cleaned.lower().startswith(("http://", "https://")):
        result = scan_github_repository(cleaned, threshold_mib=threshold_mib, token=token)
    else:
        local_root = Path(cleaned).expanduser().resolve()
        result = scan_local_repository(str(local_root), threshold_mib=threshold_mib)

    report = build_report_dict(result)
    note = generate_review_note(result)
    report.setdefault("review_note", {
        "headline": note.headline,
        "positives": list(note.positives),
        "attention_items": list(note.attention_items),
        "suggested_next_action": note.suggested_next_action,
        "scope_disclaimer": note.scope_disclaimer,
        "plain_text": note.to_plain_text(),
    })
    ctx = build_repo_context_from_report(report, local_root=local_root)
    return result, report, ctx


def format_repo_context_prompt(ctx: dict[str, Any]) -> str:
    """Compact prompt block passed to LLM or displayed inside assistant responses."""
    summary = ctx.get("summary") or {}
    langs = ctx.get("languages") or {}
    lang_str = ", ".join(f"{k} ({v})" for k, v in langs.items()) or "None detected"
    deps = ", ".join(ctx.get("dependencies") or []) or "None inspected"
    findings = ctx.get("findings") or []
    finding_lines = [
        f"- [{f.get('severity', 'Info')}] {f.get('title', 'Finding')} ({', '.join(f.get('paths') or ['root'])})"
        for f in findings[:10]
    ]
    return "\n".join([
        f"Repository: {ctx.get('repository')} ({ctx.get('source_kind')})",
        f"Files: {summary.get('files_scanned', 0)} across {summary.get('total_folders', 0)} folder(s) ({summary.get('total_size_human', '0 B')})",
        f"Core checks passed: {summary.get('checks_passed', 0)}/{summary.get('total_core_checks', 6)}",
        f"Languages detected: {lang_str}",
        f"Dependencies / manifests: {deps}",
        f"Tests present: {ctx.get('tests', {}).get('has_tests', False)} ({len(ctx.get('tests', {}).get('test_files') or [])} files)",
        "Top prioritized findings:",
        *(finding_lines or ["- None"]),
        f"Scope note: {ctx.get('audit_disclaimer', '')}",
    ])


def answer_repository_question(
    prompt: str,
    repo_context: dict[str, Any] | None,
    detection: DetectionResult,
) -> str:
    """Generate an evidence-backed, repository-aware response without inventing details."""
    if not repo_context:
        return (
            "### Repository Health & Architecture Assistant\n\n"
            "No repository scan context is attached to this request yet.\n\n"
            "**How to connect a repository:**\n"
            "1. Run a scan from the **Scanner** tab (or click **Run Live Deployment Demo Scan**), **or**\n"
            "2. Enter a local folder path or GitHub URL in the **Analyze Repository** field inside this Assistant tab.\n\n"
            "_Note: RepoHealth checks structure, sizes, documentation, tests, and Git-tracked `.env` paths via static metadata only — it never executes repository code or reads `.env` contents._"
        )

    low = prompt.lower()
    if any(k in low for k in (".env content", "print .env", "read .env", "show secret", "show api key in .env")):
        return (
            "### Security Policy: `.env` Contents Refused\n\n"
            "SYNAPSE strictly refuses to open, read, or print `.env` file contents. "
            "It only reports `.env` **file paths** and whether Git tracks them (`git ls-files` / `HEAD`).\n\n"
            f"- Tracked on Git & disk: `{repo_context.get('security_findings_meta', {}).get('tracked_env_paths') or []}`\n"
            f"- Local disk only: `{repo_context.get('security_findings_meta', {}).get('local_env_paths') or []}`\n"
            f"- Safe templates: `{repo_context.get('security_findings_meta', {}).get('template_paths') or []}`"
        )

    summary = repo_context.get("summary") or {}
    langs = repo_context.get("languages") or {}
    findings = repo_context.get("findings") or []
    cleanup = repo_context.get("cleanup_candidates") or []
    tests_info = repo_context.get("tests") or {}
    doc_info = repo_context.get("documentation") or {}
    lic_info = repo_context.get("license") or {}
    gi_info = repo_context.get("gitignore") or {}
    sec_meta = repo_context.get("security_findings_meta") or {}

    lines: list[str] = [
        f"### Repository Review — `{repo_context.get('repository', 'repository')}`",
        "",
        f"**Overview:** `{summary.get('files_scanned', 0)}` files across `{summary.get('total_folders', 0)}` folder(s) "
        f"(`{summary.get('total_size_human', '0 B')}`). Core PS-07 checks passed: **`{summary.get('checks_passed', 0)}/{summary.get('total_core_checks', 6)}`**.",
        "",
        "#### Detected Stack & Structure",
        f"- **Languages:** {', '.join(f'`{k}` ({v})' for k, v in langs.items()) or 'No recognized source extensions'}",
        f"- **Frameworks / Manifests:** {', '.join(repo_context.get('framework_hints') or []) or 'None detected'}",
        f"- **Dependencies (manifest read-only):** {', '.join(f'`{d}`' for d in (repo_context.get('dependencies') or [])[:12]) or 'None listed at root'}",
        f"- **Documentation (`README`):** `{doc_info.get('status')}` ({doc_info.get('path') or 'missing'})",
        f"- **Licence:** `{lic_info.get('status')}` ({lic_info.get('path') or 'missing'})",
        f"- **`.gitignore`:** `{gi_info.get('status')}` (ignores `.env`: `{gi_info.get('ignores_env')}`)",
        f"- **Tests (presence only):** `{tests_info.get('status')}` — {len(tests_info.get('test_files') or [])} test file(s)",
    ]

    if "security" in low or ".env" in low or "risk" in low or "secret" in low:
        lines.extend([
            "",
            "#### Security Path & Git Tracking Status",
            f"- **Git-tracked `.env` paths:** `{sec_meta.get('tracked_env_paths') or 'None'}`",
            f"- **Committed-only `.env` paths:** `{sec_meta.get('committed_env_paths') or 'None'}`",
            f"- **Local-only `.env` paths:** `{sec_meta.get('local_env_paths') or 'None'}`",
            f"- **Template placeholders (`.env.example`):** `{sec_meta.get('template_paths') or 'None'}`",
        ])

    if findings:
        lines.extend(["", "#### Prioritized Scanner Findings"])
        for idx, f in enumerate(findings[:8], 1):
            paths_txt = ", ".join(f.get("paths") or ["root"])
            lines.append(
                f"{idx}. **[{f.get('severity', 'Info')}] {f.get('title', 'Issue')}** (`{paths_txt}`)\n"
                f"   - *Why:* {f.get('reason', '')}\n"
                f"   - *Recommended Action:* {f.get('recommendation', '')}"
            )
    else:
        lines.extend(["", "#### Prioritized Scanner Findings", "- No active warnings or findings reported."])

    if cleanup:
        lines.extend(["", "#### Manual Cleanup Candidates (Non-destructive)"])
        for c in cleanup[:6]:
            lines.append(f"- `{c.get('path')}` ({c.get('size_label', '')}) — {c.get('suggested_action', '')}")

    review_note = repo_context.get("review_note") or {}
    if review_note.get("suggested_next_action"):
        lines.extend([
            "",
            "#### Reviewer Next Action",
            f"{review_note.get('suggested_next_action')}",
        ])

    lines.extend([
        "",
        f"> **Static Inspection Boundary:** {repo_context.get('audit_disclaimer', 'First-pass metadata inspection only; not a full security penetration test or runtime audit.')}",
    ])
    return "\n".join(lines)
