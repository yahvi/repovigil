"""Streamlit web dashboard for Repo Health Checker (PS-07)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.dont_write_bytecode = True

from reports import generate_review_note, to_csv, to_html, to_json, to_text
from scanner import RepositoryScanResult, scan_github_repository, scan_local_repository
from utils import GitHubApiError, ValidationError, format_bytes


PROJECT_ROOT = Path(__file__).resolve().parent

SEVERITY_BADGE = {
    "Critical": "🔴 Critical",
    "High": "🟠 High",
    "Medium": "🟡 Medium",
    "Low": "🔵 Low",
    "Info": "⚪ Info",
}


def _safe_filename(name: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in name)
    return cleaned.strip("_") or "repository"


def _render_core_checks_table(result: RepositoryScanResult) -> None:
    doc_status = (
        f"Pass ({result.documentation.path.as_posix()})"
        if result.documentation.present and not result.documentation.is_empty and result.documentation.path
        else ("Warning (Empty)" if result.documentation.present else "Warning (Missing)")
    )
    lic_status = (
        f"Pass ({result.license.path.as_posix()})"
        if result.license.present and not result.license.is_empty and result.license.path
        else ("Warning (Empty)" if result.license.present else "Low (Missing)")
    )
    gi_status = (
        f"Pass ({result.gitignore.path.as_posix()})"
        if result.gitignore.present and not result.gitignore.is_empty and result.gitignore.path
        else ("Warning (Empty)" if result.gitignore.present else "Warning (Missing)")
    )
    large_status = (
        f"Warning ({len(result.large_files.oversized)} over {result.large_files.threshold_mib:g} MiB)"
        if result.large_files.oversized
        else "Pass"
    )
    if result.git_tracking.tracked_and_on_disk or result.git_tracking.committed_only:
        env_status = (
            f"Critical ({len(result.git_tracking.tracked_and_on_disk) + len(result.git_tracking.committed_only)} tracked)"
        )
    elif result.git_tracking.on_disk_only:
        env_status = f"High ({len(result.git_tracking.on_disk_only)} local only)"
    else:
        env_status = "Pass"

    test_status = (
        f"Pass ({len(result.tests.test_files)} test file(s))"
        if result.tests.has_tests
        else "Low (None detected)"
    )

    rows = [
        {"Check": "README Documentation", "Result": doc_status},
        {"Check": "Software Licence", "Result": lic_status},
        {"Check": ".gitignore Configuration", "Result": gi_status},
        {"Check": f"Large Files (> {result.large_files.threshold_mib:g} MiB)", "Result": large_status},
        {"Check": ".env Path & Git Tracking", "Result": env_status},
        {"Check": "Automated Test Files", "Result": test_status},
    ]
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def _render_findings(result: RepositoryScanResult) -> None:
    st.subheader("Prioritized Findings & Evidence")
    if not result.findings:
        st.success("No issues flagged! All first-pass structural and .env-path checks passed.")
        return

    all_severities = ["Critical", "High", "Medium", "Low", "Info"]
    present_severities = [s for s in all_severities if any(f.severity == s for f in result.findings)]
    selected = st.multiselect(
        "Filter by severity",
        options=present_severities,
        default=present_severities,
    )

    visible = [f for f in result.findings if f.severity in selected]
    if not visible:
        st.info("No findings match the selected severity filter.")
        return

    summary_rows = [
        {
            "Issue": finding.title,
            "Severity": finding.severity,
            "Path": ", ".join(finding.paths) if finding.paths else "—",
        }
        for finding in visible
    ]
    st.dataframe(pd.DataFrame(summary_rows), width="stretch", hide_index=True)

    for idx, finding in enumerate(visible):
        badge = SEVERITY_BADGE.get(finding.severity, finding.severity)
        expanded = idx == 0 or finding.severity in {"Critical", "High"}
        with st.expander(f"{badge} — {finding.title}", expanded=expanded):
            st.markdown(f"**Severity:** {finding.severity}")
            if finding.paths:
                st.markdown("**Affected Path(s):** " + ", ".join(f"`{p}`" for p in finding.paths))
            else:
                st.markdown("**Affected Scope:** Repository root / overall structure")
            st.markdown(f"**Reason:** {finding.reason}")
            st.markdown(f"**Evidence:** {finding.evidence}")
            st.markdown(f"**Recommended Next Action:** {finding.recommendation}")


def _render_deep_dive_tabs(result: RepositoryScanResult) -> None:
    tab_xray, tab_env, tab_sizes, tab_docs, tab_cov, tab_about = st.tabs(
        [
            "Repo X-Ray",
            "Environment & Git Tracking",
            "File Sizes & Inventory",
            "Docs, Ignore & Tests",
            "Coverage & Exclusions",
            "About & Guide",
        ]
    )

    with tab_xray:
        x1, x2 = st.columns(2)
        x1.metric("Total Files", f"{result.xray.total_files:,}")
        x2.metric("Total Folders", f"{result.xray.total_folders:,}")
        cat_df = pd.DataFrame(
            [{"Category": k, "Files": v} for k, v in result.xray.categories.items()]
        )
        st.bar_chart(cat_df.set_index("Category")["Files"])
        st.dataframe(cat_df, width="stretch", hide_index=True)

    with tab_env:
        st.caption(
            "Security rule: Repo Health Checker inspects file names, paths, and Git tracking metadata only. "
            "It never opens or reads `.env` file contents."
        )
        st.markdown(f"**Git state inspected:** `{result.git_tracking.git_state_checked}`")
        if result.git_tracking.note:
            st.info(result.git_tracking.note)

        env_rows = []
        for path in result.git_tracking.tracked_and_on_disk:
            env_rows.append(
                {
                    "Path": path.as_posix(),
                    "On Disk / Branch": "Yes",
                    "Tracked by Git": "Yes",
                    "Classification": "Critical — Tracked .env",
                }
            )
        for path in result.git_tracking.committed_only:
            env_rows.append(
                {
                    "Path": path.as_posix(),
                    "On Disk / Branch": "No",
                    "Tracked by Git": "Yes (HEAD/Index)",
                    "Classification": "Critical — Committed .env",
                }
            )
        for path in result.git_tracking.on_disk_only:
            env_rows.append(
                {
                    "Path": path.as_posix(),
                    "On Disk / Branch": "Yes",
                    "Tracked by Git": "No",
                    "Classification": "High — Local .env only",
                }
            )
        for path in result.env_detection.template_paths:
            env_rows.append(
                {
                    "Path": path.as_posix(),
                    "On Disk / Branch": "Yes",
                    "Tracked by Git": "Template",
                    "Classification": "Info — Template (.env.example/.sample)",
                }
            )

        if env_rows:
            st.dataframe(pd.DataFrame(env_rows), width="stretch", hide_index=True)
        else:
            st.success("No `.env` or `.env.*` paths detected.")

    with tab_sizes:
        c1, c2, c3 = st.columns(3)
        c1.metric("Regular Files", f"{result.large_files.regular_file_count:,}")
        c2.metric("Total Regular Size", format_bytes(result.large_files.total_bytes))
        c3.metric("Largest Regular File", format_bytes(result.large_files.largest_bytes))

        if result.large_files.oversized:
            st.markdown(f"**Oversized files (> {result.large_files.threshold_mib:g} MiB):**")
            df_large = pd.DataFrame(
                [
                    {
                        "Path": item.relative_path,
                        "Size (MiB)": item.size_mib,
                        "Size (Bytes)": item.size_bytes,
                    }
                    for item in result.large_files.oversized
                ]
            )
            st.dataframe(df_large, width="stretch", hide_index=True)
            st.bar_chart(df_large.set_index("Path")["Size (MiB)"])
        else:
            st.success(
                f"No files exceed the {result.large_files.threshold_mib:g} MiB threshold."
            )

        if result.large_files.empty_files:
            with st.expander(f"Empty files ({len(result.large_files.empty_files)})"):
                for entry in result.large_files.empty_files:
                    st.code(entry.relative.as_posix(), language=None)

    with tab_docs:
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("#### Documentation (README)")
            st.write(f"**Status:** {result.documentation.status}")
            if result.documentation.path:
                st.write(f"**Path:** `{result.documentation.path.as_posix()}`")
                st.write(f"**Size:** {format_bytes(result.documentation.size_bytes)}")
            if result.documentation.sections_checked:
                sections = (
                    ", ".join(result.documentation.sections_found)
                    if result.documentation.sections_found
                    else "None matched heuristics"
                )
                st.write(f"**Detected sections:** {sections}")
            if result.documentation.nested_readmes:
                st.write(
                    "**Nested READMEs:** "
                    + ", ".join(f"`{p.as_posix()}`" for p in result.documentation.nested_readmes)
                )

            st.markdown("#### Software Licence")
            st.write(f"**Status:** {result.license.status}")
            if result.license.path:
                st.write(f"**Path:** `{result.license.path.as_posix()}`")

        with col_b:
            st.markdown("#### .gitignore Rules")
            st.write(f"**Status:** {result.gitignore.status}")
            if result.gitignore.patterns_checked:
                patterns = (
                    ", ".join(f"`{p}`" for p in result.gitignore.detected_patterns)
                    if result.gitignore.detected_patterns
                    else "No common rules matched"
                )
                st.markdown(f"**Detected patterns:** {patterns}")
                st.write(
                    f"**Ignores .env:** {'Yes' if result.gitignore.ignores_env else 'Not matched'}"
                )

            st.markdown("#### Automated Tests (Presence Only)")
            st.write(f"**Status:** {result.tests.status}")
            st.write(f"**Test files found:** {len(result.tests.test_files)}")
            if result.tests.detected_frameworks:
                st.write(
                    "**Detected frameworks/configs:** "
                    + ", ".join(result.tests.detected_frameworks)
                )
            if result.tests.test_files:
                with st.expander("View detected test files"):
                    for p in result.tests.test_files:
                        st.code(p.as_posix(), language=None)

    with tab_cov:
        meta = result.metadata
        st.write(f"**Folders opened:** {meta.folders_opened:,}")
        st.write(f"**Scan completeness:** {'Incomplete (truncated)' if meta.truncated else 'Complete'}")
        if meta.truncation_reason:
            st.warning(meta.truncation_reason)
        st.write("**Default excluded folder names:** " + ", ".join(f"`{d}`" for d in meta.excluded_dir_rules))
        if meta.excluded_paths:
            with st.expander(f"Excluded folders skipped during scan ({len(meta.excluded_paths)})"):
                for p in meta.excluded_paths:
                    st.code(p.as_posix(), language=None)
        if meta.skipped_links:
            with st.expander(f"Skipped symlinks/mapped folders ({len(meta.skipped_links)})"):
                for p in meta.skipped_links:
                    st.code(p.as_posix(), language=None)
        if meta.read_problems:
            st.error(f"Encountered {len(meta.read_problems)} read problem(s) during scan.")
            for prob in meta.read_problems:
                st.write(f"- `{prob.relative.as_posix()}`: {prob.operation} ({prob.reason})")

    with tab_about:
        st.markdown("### About Repo Health Checker (PS-07)")
        st.write(
            "Repo Health Checker performs a rule-based first-pass inspection of local folders or public GitHub "
            "repositories without executing repository code, reading `.env` contents, or auto-deleting files."
        )
        st.markdown(
            "**Planned future scope (not yet implemented):** Dependency vulnerability analysis, advanced secret "
            "pattern scanning, CI/CD workflow hooks, and custom rule profiles."
        )


def _render_downloads(result: RepositoryScanResult) -> None:
    st.subheader("Downloadable Reports")
    stem = _safe_filename(result.metadata.repository_name)
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button(
        "Download JSON",
        data=to_json(result),
        file_name=f"repo_health_{stem}.json",
        mime="application/json",
        width="stretch",
    )
    c2.download_button(
        "Download CSV",
        data=to_csv(result),
        file_name=f"repo_health_{stem}.csv",
        mime="text/csv",
        width="stretch",
    )
    c3.download_button(
        "Download HTML",
        data=to_html(result),
        file_name=f"repo_health_{stem}.html",
        mime="text/html",
        width="stretch",
    )
    c4.download_button(
        "Download Text Report",
        data=to_text(result, full=True),
        file_name=f"repo_health_{stem}.txt",
        mime="text/plain",
        width="stretch",
    )


def main() -> None:
    st.set_page_config(
        page_title="Repo Health Checker",
        page_icon="🩺",
        layout="wide",
    )

    st.markdown(
        """
        <style>
        .stApp {
            background: radial-gradient(circle at 82% 18%, rgba(200, 75, 134, 0.16), rgba(7, 5, 8, 0) 48%), #070508;
        }
        [data-testid="stMetric"] {
            background: rgba(18, 11, 17, 0.85);
            border: 1px solid rgba(255, 255, 255, 0.09);
            border-radius: 14px;
            padding: 0.9rem 1rem;
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #ffd1c7 0%, #f089a3 55%, #c84b86 100%);
            color: #160914;
            font-weight: 700;
            border: none;
            border-radius: 999px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("Repo Health Checker")
    st.caption(
        "First-pass repository health & configuration scanner for developers, reviewers, and faculty. "
        "Inspects structure, documentation, sizes, and `.env` tracking without executing code or reading `.env` contents."
    )

    with st.sidebar:
        st.header("Scan Configuration")
        scan_mode = st.radio(
            "Select scan source",
            options=["Local Project Folder", "GitHub Repository URL"],
        )

        threshold_mib = st.number_input(
            "Large-file threshold (MiB)",
            min_value=0.05,
            max_value=1024.0,
            value=1.0,
            step=0.25,
            format="%.2f",
        )

        local_path = ""
        github_url = ""
        github_token = ""

        if scan_mode == "Local Project Folder":
            st.markdown("**Quick sample presets:**")
            p1, p2, p3 = st.columns(3)
            if p1.button("good", width="stretch"):
                st.session_state["local_folder_input"] = str(PROJECT_ROOT / "samples" / "good")
            if p2.button("bad", width="stretch"):
                st.session_state["local_folder_input"] = str(PROJECT_ROOT / "samples" / "bad")
            if p3.button("messy", width="stretch"):
                st.session_state["local_folder_input"] = str(PROJECT_ROOT / "samples" / "messy")

            if "local_folder_input" not in st.session_state:
                st.session_state["local_folder_input"] = str(PROJECT_ROOT / "samples" / "good")

            local_path = st.text_input(
                "Local folder path",
                key="local_folder_input",
                placeholder=r"C:\path\to\project",
            )
        else:
            github_url = st.text_input(
                "GitHub repository URL",
                value="https://github.com/AiNexus-Club/Synapse_7",
                placeholder="https://github.com/owner/repo",
            )
            github_token = st.text_input(
                "GitHub token (optional, for rate limits/private repos)",
                type="password",
                help="Never saved or included in exported reports.",
            )

        start_scan = st.button("Start Scan", type="primary", width="stretch")

    if start_scan:
        with st.status("Running repository health scan...", expanded=True) as status_box:
            def on_progress(_step: str, label: str) -> None:
                status_box.write(f"✓ {label}")

            try:
                if scan_mode == "Local Project Folder":
                    result = scan_local_repository(
                        local_path,
                        threshold_mib=threshold_mib,
                        progress_callback=on_progress,
                    )
                else:
                    result = scan_github_repository(
                        github_url,
                        threshold_mib=threshold_mib,
                        token=github_token or None,
                        progress_callback=on_progress,
                    )
                st.session_state["scan_result"] = result
                st.session_state.pop("scan_error", None)
                status_box.update(label="Analysis completed!", state="complete", expanded=False)
            except (ValidationError, GitHubApiError, OSError) as exc:
                st.session_state["scan_error"] = str(exc)
                st.session_state.pop("scan_result", None)
                status_box.update(label="Scan could not complete", state="error", expanded=True)

    if "scan_error" in st.session_state:
        st.error(st.session_state["scan_error"])
        return

    result: RepositoryScanResult | None = st.session_state.get("scan_result")
    if result is None:
        st.info(
            "Choose a **Local Project Folder** or **GitHub Repository URL** in the sidebar and click **Start Scan**."
        )
        return

    meta = result.metadata
    st.markdown(f"### Repository Health Report: `{meta.repository_name}`")
    st.caption(
        f"Source: **{meta.source_kind}** (`{meta.target}`) | "
        f"Scanned at: `{meta.scanned_at_utc}` | "
        f"Large-file cutoff: `{meta.threshold_mib:g} MiB`"
    )

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Files Scanned", f"{result.large_files.regular_file_count:,}")
    m2.metric("Total Findings", len(result.findings))
    m3.metric("Core Checks Passed", f"{result.checks_passed}/{result.total_core_checks}")
    m4.metric("Critical Findings", result.count_by_severity("Critical"))
    m5.metric(
        "High / Medium Warnings",
        result.count_by_severity("High") + result.count_by_severity("Medium"),
    )

    note = generate_review_note(result)
    st.info(note.to_markdown())
    with st.expander("Copyable plain-text review comment"):
        st.code(note.to_plain_text(), language=None)

    col_left, col_right = st.columns([1, 1.35])
    with col_left:
        st.subheader("Core Repository Checks")
        _render_core_checks_table(result)
    with col_right:
        _render_findings(result)

    st.divider()
    _render_deep_dive_tabs(result)
    st.divider()
    _render_downloads(result)


if __name__ == "__main__":
    main()
