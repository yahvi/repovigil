import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from scanner import scan_github_repository
from utils import GitHubApiError, ValidationError, fetch_github_repository, parse_github_url


SCRIPT = Path(__file__).resolve().parents[1] / "repocheck.py"
SAMPLES_GOOD = Path(__file__).resolve().parents[1] / "samples" / "good"


def _mock_response(status_code: int, payload: dict | None = None, headers: dict | None = None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    resp.json.return_value = payload or {}
    return resp


class GitHubAndCliTests(unittest.TestCase):
    def test_parse_github_url_variants(self):
        self.assertEqual(
            parse_github_url("https://github.com/AiNexus-Club/Synapse_7"),
            ("AiNexus-Club", "Synapse_7", None),
        )
        self.assertEqual(
            parse_github_url("https://github.com/AiNexus-Club/Synapse_7.git"),
            ("AiNexus-Club", "Synapse_7", None),
        )
        self.assertEqual(
            parse_github_url("https://github.com/owner/repo/tree/dev"),
            ("owner", "repo", "dev"),
        )
        self.assertEqual(
            parse_github_url("owner/repo"),
            ("owner", "repo", None),
        )

        for bad in ("", "https://gitlab.com/owner/repo", "https://github.com/onlyowner", "not a url"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    parse_github_url(bad)

    def test_fetch_github_repository_handles_errors(self):
        session_404 = MagicMock()
        session_404.get.return_value = _mock_response(404)
        with self.assertRaisesRegex(GitHubApiError, "not found"):
            fetch_github_repository("https://github.com/owner/missing", session=session_404)

        session_403 = MagicMock()
        session_403.get.return_value = _mock_response(403, headers={"X-RateLimit-Remaining": "0"})
        with self.assertRaisesRegex(GitHubApiError, "rate limit"):
            fetch_github_repository("https://github.com/owner/repo", session=session_403)

        session_409 = MagicMock()
        session_409.get.side_effect = [
            _mock_response(200, {"name": "empty", "owner": {"login": "owner"}, "default_branch": "main"}),
            _mock_response(409),
        ]
        with self.assertRaisesRegex(GitHubApiError, "empty"):
            fetch_github_repository("https://github.com/owner/empty", session=session_409)

    def test_scan_github_repository_with_mocked_tree(self):
        session = MagicMock()
        session.get.side_effect = [
            _mock_response(
                200,
                {
                    "name": "DemoRepo",
                    "owner": {"login": "octocat"},
                    "html_url": "https://github.com/octocat/DemoRepo",
                    "default_branch": "main",
                    "private": False,
                    "stargazers_count": 5,
                },
            ),
            _mock_response(
                200,
                {
                    "truncated": True,
                    "tree": [
                        {"path": "README.md", "type": "blob", "size": 250},
                        {"path": ".env", "type": "blob", "size": 40},
                        {"path": "data/big.bin", "type": "blob", "size": 2 * 1024 * 1024},
                        {"path": "node_modules/pkg/index.js", "type": "blob", "size": 100},
                        {"path": "tests/test_main.py", "type": "blob", "size": 120},
                    ],
                },
            ),
        ]

        # Patch fetch_github_repository inside scanner.repository_scanner or test via helper
        from unittest.mock import patch

        with patch("scanner.repository_scanner.fetch_github_repository") as mocked_fetch:
            mocked_fetch.return_value = fetch_github_repository(
                "https://github.com/octocat/DemoRepo",
                session=session,
            )
            result = scan_github_repository("https://github.com/octocat/DemoRepo", threshold_mib=1.0)

        self.assertEqual(result.metadata.source_kind, "github")
        self.assertTrue(result.metadata.truncated)
        self.assertEqual(result.git_tracking.tracked_and_on_disk, (Path(".env"),))
        self.assertEqual(len(result.large_files.oversized), 1)
        self.assertIn(Path("node_modules"), result.metadata.excluded_paths)
        finding_types = {f.type for f in result.findings}
        self.assertIn("tracked_env", finding_types)
        self.assertIn("large_file", finding_types)
        self.assertIn("incomplete_scan", finding_types)

    def test_cli_exit_codes_and_json_format(self):
        proc_ok = subprocess.run(
            [sys.executable, os.fspath(SCRIPT), os.fspath(SAMPLES_GOOD), "--format", "json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
        payload = json.loads(proc_ok.stdout)
        self.assertEqual(payload["repository"], "good")

        proc_bad = subprocess.run(
            [sys.executable, os.fspath(SCRIPT), os.fspath(SAMPLES_GOOD / "nonexistent_dir")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc_bad.returncode, 2)


if __name__ == "__main__":
    unittest.main()
