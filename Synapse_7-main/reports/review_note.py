"""Automatic project review note generator for evaluators and teammates."""

from __future__ import annotations

from dataclasses import dataclass

from scanner.repository_scanner import RepositoryScanResult


@dataclass(frozen=True)
class ReviewNote:
    """Structured reviewer summary with evidence-based next actions."""

    headline: str
    positives: tuple[str, ...]
    attention_items: tuple[str, ...]
    suggested_next_action: str
    scope_disclaimer: str

    def to_plain_text(self) -> str:
        lines = ["Repository Review Note", self.headline]
        if self.positives:
            lines.append("Observed strengths:")
            for item in self.positives:
                lines.append(f"  + {item}")
        if self.attention_items:
            lines.append("Items needing attention:")
            for item in self.attention_items:
                lines.append(f"  - {item}")
        lines.append(f"Suggested next action: {self.suggested_next_action}")
        lines.append(f"Scope note: {self.scope_disclaimer}")
        return "\n".join(lines)

    def to_markdown(self) -> str:
        parts = ["### Repository Review Note", self.headline]
        if self.positives:
            parts.append("**Observed strengths:**\n" + "\n".join(f"- {item}" for item in self.positives))
        if self.attention_items:
            parts.append("**Items needing attention:**\n" + "\n".join(f"- {item}" for item in self.attention_items))
        parts.append(f"**Suggested next action:** {self.suggested_next_action}")
        parts.append(f"> **Scope note:** {self.scope_disclaimer}")
        return "\n\n".join(parts)


def generate_review_note(result: RepositoryScanResult) -> ReviewNote:
    """Create a concise reviewer note summarizing strengths, prioritized risks, and next actions."""
    positives: list[str] = []
    if result.documentation.present and not result.documentation.is_empty:
        doc_path = result.documentation.path.as_posix() if result.documentation.path else "README"
        positives.append(f"Root documentation is present (`{doc_path}`).")
    if result.license.present and not result.license.is_empty:
        lic_path = result.license.path.as_posix() if result.license.path else "LICENSE"
        positives.append(f"Licence file is present (`{lic_path}`).")
    if result.gitignore.present:
        positives.append("Root `.gitignore` configuration is present.")
    if not result.large_files.oversized and result.large_files.regular_file_count > 0:
        positives.append(
            f"All {result.large_files.regular_file_count:,} regular files are within the "
            f"{result.large_files.threshold_mib:g} MiB threshold."
        )
    if not result.env_detection.sensitive_paths and not result.git_tracking.committed_only:
        positives.append("No sensitive `.env` paths were detected in the scanned scope.")
    if result.tests.has_tests:
        positives.append(
            f"Automated test files detected ({len(result.tests.test_files)} test file(s))."
        )

    actionable = [f for f in result.findings if f.severity != "Info"]
    attention_items = tuple(
        f"[{finding.severity}] {finding.title}: {finding.evidence}"
        for finding in actionable[:6]
    )

    if not actionable:
        headline = (
            f"The scanned repository `{result.metadata.repository_name}` passed all "
            f"{result.total_core_checks} first-pass structural checks."
        )
        next_action = (
            "Proceed to inspect the README and source architecture directly; no immediate "
            "structural or .env-path flags were raised."
        )
    else:
        critical_count = result.count_by_severity("Critical")
        high_count = result.count_by_severity("High")
        if critical_count:
            headline = (
                f"`{result.metadata.repository_name}` has {critical_count} critical finding(s) "
                "that should be reviewed before sharing or deploying."
            )
        elif high_count:
            headline = (
                f"`{result.metadata.repository_name}` has {high_count} high-priority item(s) "
                "alongside general repository health notes."
            )
        else:
            headline = (
                f"`{result.metadata.repository_name}` passed critical path checks, with "
                f"{len(actionable)} documentation/hygiene item(s) to review."
            )

        steps: list[str] = []
        top_types = {f.type for f in actionable}
        if "tracked_env" in top_types or "committed_env" in top_types:
            steps.append(
                "review the Git-tracked `.env` path(s) first and rotate any real credentials if exposed"
            )
        elif "env_file" in top_types:
            steps.append(
                "verify the local `.env` path(s) remain untracked and covered by `.gitignore`"
            )
        if "large_file" in top_types:
            steps.append("inspect the oversized file(s) to confirm whether they belong in source control")
        if "missing_readme" in top_types or "empty_readme" in top_types:
            steps.append("request or add root setup instructions in `README.md`")
        if "missing_tests" in top_types:
            steps.append("ask the author about automated test coverage")
        if not steps:
            steps.append(actionable[0].recommendation.rstrip("."))

        next_action = steps[0][0].upper() + steps[0][1:]
        if len(steps) > 1:
            next_action += ", then " + ", and ".join(steps[1:])
        next_action += "."

    disclaimer = (
        "This automated first-pass inspects file names, sizes, and Git tracking metadata without "
        "executing repository code or reading `.env` file contents. Manual review is still required "
        "to verify code correctness, test execution, and whether flagged `.env` files hold real secrets."
    )

    return ReviewNote(
        headline=headline,
        positives=tuple(positives),
        attention_items=attention_items,
        suggested_next_action=next_action,
        scope_disclaimer=disclaimer,
    )
