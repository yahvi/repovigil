"""Structured report serialization (JSON, CSV, HTML, and plain text)."""

from __future__ import annotations

import csv
import html
import io
import json
from typing import Any

from reports.review_note import generate_review_note
from scanner.repository_scanner import RepositoryScanResult
from utils.file_utils import format_bytes


def build_report_dict(result: RepositoryScanResult) -> dict[str, Any]:
    """Convert a RepositoryScanResult into a JSON-serializable report dictionary."""
    note = generate_review_note(result)
    meta = result.metadata
    return {
        "repository": meta.repository_name,
        "source_kind": meta.source_kind,
        "target": meta.target,
        "branch": meta.branch,
        "repo_url": meta.repo_url,
        "scanned_at_utc": meta.scanned_at_utc,
        "threshold_mib": meta.threshold_mib,
        "summary": {
            "files_scanned": result.large_files.regular_file_count,
            "total_bytes": result.large_files.total_bytes,
            "total_size_human": format_bytes(result.large_files.total_bytes),
            "checks_passed": result.checks_passed,
            "total_core_checks": result.total_core_checks,
            "critical_findings": result.count_by_severity("Critical"),
            "high_findings": result.count_by_severity("High"),
            "medium_findings": result.count_by_severity("Medium"),
            "low_findings": result.count_by_severity("Low"),
            "info_findings": result.count_by_severity("Info"),
        },
        "checks": {
            "documentation": {
                "status": result.documentation.status,
                "path": result.documentation.path.as_posix() if result.documentation.path else None,
                "is_empty": result.documentation.is_empty,
                "size_bytes": result.documentation.size_bytes,
                "sections_checked": result.documentation.sections_checked,
                "sections_found": list(result.documentation.sections_found),
                "nested_readmes": [p.as_posix() for p in result.documentation.nested_readmes],
            },
            "license": {
                "status": result.license.status,
                "path": result.license.path.as_posix() if result.license.path else None,
                "is_empty": result.license.is_empty,
                "size_bytes": result.license.size_bytes,
            },
            "gitignore": {
                "status": result.gitignore.status,
                "path": result.gitignore.path.as_posix() if result.gitignore.path else None,
                "is_empty": result.gitignore.is_empty,
                "size_bytes": result.gitignore.size_bytes,
                "patterns_checked": result.gitignore.patterns_checked,
                "detected_patterns": list(result.gitignore.detected_patterns),
                "ignores_env": result.gitignore.ignores_env,
                "nested_gitignores": [p.as_posix() for p in result.gitignore.nested_gitignores],
            },
            "large_files": {
                "threshold_mib": result.large_files.threshold_mib,
                "threshold_bytes": result.large_files.threshold_bytes,
                "regular_file_count": result.large_files.regular_file_count,
                "largest_bytes": result.large_files.largest_bytes,
                "largest_path": result.large_files.largest_path,
                "oversized": [
                    {
                        "path": item.relative_path,
                        "size_bytes": item.size_bytes,
                        "size_mib": item.size_mib,
                    }
                    for item in result.large_files.oversized
                ],
                "empty_files": [item.relative.as_posix() for item in result.large_files.empty_files],
            },
            "env_detection": {
                "sensitive_paths": [p.as_posix() for p in result.env_detection.sensitive_paths],
                "template_paths": [p.as_posix() for p in result.env_detection.template_paths],
                "contents_read": False,
            },
            "git_tracking": {
                "available": result.git_tracking.available,
                "git_state_checked": result.git_tracking.git_state_checked,
                "note": result.git_tracking.note,
                "tracked_and_on_disk": [p.as_posix() for p in result.git_tracking.tracked_and_on_disk],
                "committed_only": [p.as_posix() for p in result.git_tracking.committed_only],
                "on_disk_only": [p.as_posix() for p in result.git_tracking.on_disk_only],
            },
            "tests": {
                "status": result.tests.status,
                "has_tests": result.tests.has_tests,
                "test_directories": [p.as_posix() for p in result.tests.test_directories],
                "test_files": [p.as_posix() for p in result.tests.test_files],
                "config_files": [p.as_posix() for p in result.tests.config_files],
                "detected_frameworks": list(result.tests.detected_frameworks),
            },
        },
        "xray": {
            "total_files": result.xray.total_files,
            "total_folders": result.xray.total_folders,
            "categories": dict(result.xray.categories),
            "tree": result.xray.tree,
        },
        "cleanup_suggestions": [
            {
                "path": item.path,
                "category": item.category,
                "reason": item.reason,
                "size_label": item.size_label,
                "suggested_action": item.suggested_action,
            }
            for item in result.cleanup_suggestions
        ],
        "coverage": {
            "folders_opened": meta.folders_opened,
            "total_entries": meta.total_entries,
            "excluded_dir_rules": list(meta.excluded_dir_rules),
            "excluded_paths": [p.as_posix() for p in meta.excluded_paths],
            "skipped_links": [p.as_posix() for p in meta.skipped_links],
            "skipped_special": [p.as_posix() for p in meta.skipped_special],
            "read_problems": [
                {
                    "path": p.relative.as_posix(),
                    "operation": p.operation,
                    "reason": p.reason,
                }
                for p in meta.read_problems
            ],
            "truncated": meta.truncated,
            "truncation_reason": meta.truncation_reason,
        },
        "findings": [
            {
                "id": finding.id,
                "type": finding.type,
                "severity": finding.severity,
                "title": finding.title,
                "paths": list(finding.paths),
                "reason": finding.reason,
                "evidence": finding.evidence,
                "recommendation": finding.recommendation,
            }
            for finding in result.findings
        ],
        "review_note": {
            "headline": note.headline,
            "positives": list(note.positives),
            "attention_items": list(note.attention_items),
            "suggested_next_action": note.suggested_next_action,
            "scope_disclaimer": note.scope_disclaimer,
            "plain_text": note.to_plain_text(),
        },
    }


def to_json(result: RepositoryScanResult, indent: int = 2) -> str:
    """Serialize the scan result to formatted JSON."""
    return json.dumps(build_report_dict(result), indent=indent)


def to_csv(result: RepositoryScanResult) -> str:
    """Serialize prioritized findings and scan metadata to CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Repository",
            "Source",
            "Scanned At (UTC)",
            "Severity",
            "Type",
            "Title",
            "Affected Paths",
            "Reason",
            "Evidence",
            "Recommendation",
        ]
    )
    meta = result.metadata
    if not result.findings:
        writer.writerow(
            [
                meta.repository_name,
                meta.source_kind,
                meta.scanned_at_utc,
                "Info",
                "no_issues",
                "No prioritized issues detected",
                "",
                "All first-pass checks passed.",
                f"Files scanned: {result.large_files.regular_file_count}",
                "Proceed to manual code review.",
            ]
        )
    else:
        for finding in result.findings:
            writer.writerow(
                [
                    meta.repository_name,
                    meta.source_kind,
                    meta.scanned_at_utc,
                    finding.severity,
                    finding.type,
                    finding.title,
                    "; ".join(finding.paths),
                    finding.reason,
                    finding.evidence,
                    finding.recommendation,
                ]
            )
    return output.getvalue()


def to_html(result: RepositoryScanResult) -> str:
    """Render a standalone, XSS-safe HTML repository health report."""
    note = generate_review_note(result)
    meta = result.metadata

    def esc(value: object) -> str:
        return html.escape(str(value), quote=True)

    severity_colors = {
        "Critical": "#b91c1c",
        "High": "#c2410c",
        "Medium": "#b45309",
        "Low": "#1d4ed8",
        "Info": "#475569",
    }

    findings_rows = []
    for finding in result.findings:
        color = severity_colors.get(finding.severity, "#475569")
        paths_html = "<br>".join(f"<code>{esc(p)}</code>" for p in finding.paths) or "<em>Repository-level</em>"
        findings_rows.append(
            f"<tr>"
            f"<td><span class='badge' style='background:{color}'>{esc(finding.severity)}</span></td>"
            f"<td><strong>{esc(finding.title)}</strong><br><small>{esc(finding.reason)}</small></td>"
            f"<td>{paths_html}</td>"
            f"<td>{esc(finding.evidence)}</td>"
            f"<td>{esc(finding.recommendation)}</td>"
            f"</tr>"
        )

    if not findings_rows:
        findings_rows.append(
            "<tr><td colspan='5'>No issues flagged in the first-pass scan.</td></tr>"
        )

    excluded = ", ".join(esc(p.as_posix()) for p in meta.excluded_paths) or "None encountered"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Repo Health Report - {esc(meta.repository_name)}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 2rem auto; max-width: 1024px; color: #0f172a; line-height: 1.5; padding: 0 1rem; }}
    h1, h2 {{ margin-bottom: 0.5rem; }}
    .meta {{ color: #475569; font-size: 0.92rem; margin-bottom: 1.5rem; }}
    .cards {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin: 1rem 0 1.5rem; }}
    .card {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.9rem; background: #f8fafc; }}
    .card .num {{ font-size: 1.6rem; font-weight: 700; }}
    .note {{ border-left: 4px solid #2563eb; background: #eff6ff; padding: 1rem; border-radius: 4px; margin: 1.5rem 0; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 1rem; font-size: 0.92rem; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 0.65rem; text-align: left; vertical-align: top; }}
    th {{ background: #f1f5f9; }}
    .badge {{ display: inline-block; color: #fff; padding: 0.15rem 0.5rem; border-radius: 999px; font-size: 0.8rem; font-weight: 600; }}
    code {{ background: #f1f5f9; padding: 0.1rem 0.3rem; border-radius: 4px; }}
  </style>
</head>
<body>
  <h1>Repo Health Report: {esc(meta.repository_name)}</h1>
  <div class="meta">
    Source: <strong>{esc(meta.source_kind)}</strong> ({esc(meta.target)}) |
    Scanned at: {esc(meta.scanned_at_utc)} |
    Threshold: {esc(meta.threshold_mib)} MiB |
    Git state: {esc(result.git_tracking.git_state_checked)}
  </div>
  <div class="cards">
    <div class="card"><div>Files Scanned</div><div class="num">{result.large_files.regular_file_count:,}</div></div>
    <div class="card"><div>Core Checks Passed</div><div class="num">{result.checks_passed}/{result.total_core_checks}</div></div>
    <div class="card"><div>Critical Findings</div><div class="num">{result.count_by_severity("Critical")}</div></div>
    <div class="card"><div>High Findings</div><div class="num">{result.count_by_severity("High")}</div></div>
  </div>
  <div class="note">
    <h2>Repository Review Note</h2>
    <p>{esc(note.headline)}</p>
    <p><strong>Suggested next action:</strong> {esc(note.suggested_next_action)}</p>
    <p><small>{esc(note.scope_disclaimer)}</small></p>
  </div>
  <h2>Prioritized Findings</h2>
  <table>
    <thead><tr><th>Severity</th><th>Finding</th><th>Paths</th><th>Evidence</th><th>Recommendation</th></tr></thead>
    <tbody>
      {"".join(findings_rows)}
    </tbody>
  </table>
  <h2>Scan Coverage &amp; Exclusions</h2>
  <p><strong>Excluded directories matched:</strong> {excluded}</p>
  <p><strong>Default exclusion rules:</strong> {esc(", ".join(meta.excluded_dir_rules))}</p>
</body>
</html>
"""


def to_text(result: RepositoryScanResult, full: bool = False) -> str:
    """Format a readable plain-text report with review note and prioritized findings first."""
    note = generate_review_note(result)
    meta = result.metadata
    limit = None if full else 10

    def format_list(label: str, items: list[str] | tuple[str, ...]) -> list[str]:
        if not items:
            return [f"  {label:<24} none"]
        lines = [f"  {label:<24} {len(items):,}"]
        shown = items if limit is None else items[:limit]
        for item in shown:
            lines.append(f"    {item}")
        if limit is not None and len(items) > limit:
            lines.append(f"    ... and {len(items) - limit:,} more (use --full)")
        return lines

    sections: list[list[str]] = []
    sections.append(
        [
            f"Repo health for {meta.repository_name}",
            f"  Source: {meta.source_kind} ({meta.target})",
            f"  Scanned: {meta.scanned_at_utc} | Threshold: {meta.threshold_mib:g} MiB",
        ]
    )

    sections.append(note.to_plain_text().splitlines())

    prioritized_lines = ["Prioritized findings"]
    if not result.findings:
        prioritized_lines.append("  None — all first-pass checks look clean.")
    else:
        shown_findings = result.findings if limit is None else result.findings[:limit]
        for finding in shown_findings:
            prioritized_lines.append(f"  [{finding.severity.upper()}] {finding.title}")
            prioritized_lines.append(f"    Evidence: {finding.evidence}")
            prioritized_lines.append(f"    Next: {finding.recommendation}")
        if limit is not None and len(result.findings) > limit:
            prioritized_lines.append(
                f"  ... and {len(result.findings) - limit:,} more findings (use --full)"
            )
    sections.append(prioritized_lines)

    doc_val = (
        f"found ({result.documentation.path.as_posix()})"
        if result.documentation.present and result.documentation.path
        else "missing"
    )
    if result.documentation.present and result.documentation.is_empty:
        doc_val += " [EMPTY]"
    lic_val = (
        f"found ({result.license.path.as_posix()})"
        if result.license.present and result.license.path
        else "missing"
    )
    if result.license.present and result.license.is_empty:
        lic_val += " [EMPTY]"
    gi_val = (
        f"found ({result.gitignore.path.as_posix()})"
        if result.gitignore.present and result.gitignore.path
        else "missing"
    )
    if result.gitignore.present and result.gitignore.is_empty:
        gi_val += " [EMPTY]"
    sections.append(
        [
            "Core checks",
            f"  {'README':<24} {doc_val}",
            f"  {'License':<24} {lic_val}",
            f"  {'.gitignore':<24} {gi_val}",
            f"  {'Tests':<24} {result.tests.status} ({len(result.tests.test_files)} test file(s))",
        ]
    )

    size_lines = [
        "File sizes",
        f"  {'Regular files found':<24} {result.large_files.regular_file_count:,}",
        f"  {'Total regular bytes':<24} {result.large_files.total_bytes:,}",
        f"  {'Largest regular file':<24} {result.large_files.largest_bytes:,} bytes",
    ]
    size_lines.extend(
        format_list(
            f"Over {meta.threshold_mib:g} MiB",
            [f"{item.relative_path} ({item.size_bytes:,} bytes)" for item in result.large_files.oversized],
        )
    )
    size_lines.extend(
        format_list(
            "Empty files",
            [item.relative.as_posix() for item in result.large_files.empty_files],
        )
    )
    sections.append(size_lines)

    env_lines = [
        "Environment files",
        f"  {'Git state':<24} {result.git_tracking.git_state_checked}",
    ]
    if result.git_tracking.available:
        env_lines.extend(
            format_list(
                "Tracked and on disk",
                [p.as_posix() for p in result.git_tracking.tracked_and_on_disk],
            )
        )
        env_lines.extend(
            format_list(
                "Tracked/committed only",
                [p.as_posix() for p in result.git_tracking.committed_only],
            )
        )
        env_lines.extend(
            format_list(
                "On disk only",
                [p.as_posix() for p in result.git_tracking.on_disk_only],
            )
        )
    else:
        env_lines.extend(
            format_list(
                ".env on disk",
                [p.as_posix() for p in result.git_tracking.on_disk_only],
            )
        )
    if result.env_detection.template_paths:
        env_lines.extend(
            format_list(
                "Template .env files",
                [p.as_posix() for p in result.env_detection.template_paths],
            )
        )
    sections.append(env_lines)

    cov_lines = [
        "Scan coverage",
        f"  {'Folders opened':<24} {meta.folders_opened:,}",
        f"  {'Scan status':<24} {'Incomplete (truncated)' if meta.truncated else 'Complete'}",
    ]
    cov_lines.extend(format_list("Excluded folders", [p.as_posix() for p in meta.excluded_paths]))
    cov_lines.extend(format_list("Skipped links", [p.as_posix() for p in meta.skipped_links]))
    cov_lines.extend(
        format_list(
            "Read problems",
            [f"{p.relative.as_posix()}: {p.operation} ({p.reason})" for p in meta.read_problems],
        )
    )
    sections.append(cov_lines)

    return "\n\n".join("\n".join(sec) for sec in sections)
