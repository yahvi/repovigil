import csv
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reports import generate_review_note, to_csv, to_html, to_json, to_text
from scanner import ONE_MIB, scan_local_repository


class PrioritizerAndReportsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = (Path(self.temp.name) / "review_project").resolve()
        self.root.mkdir()

    def put(self, relative: str, data: bytes = b"x") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_findings_are_sorted_by_severity_and_exported_cleanly(self):
        self.put("app.py", b"print('hello')")
        self.put("backup.zip", b"z" * (ONE_MIB + 512))
        self.put(".env", b"SECRET=placeholder")

        if shutil.which("git") is not None:
            for args in (
                ["init", "-q"],
                ["add", ".env"],
                ["-c", "user.name=Tester", "-c", "user.email=tester@example.invalid", "commit", "-qm", "init"],
            ):
                subprocess.run(["git", "-C", os.fspath(self.root), *args], check=True)

        result = scan_local_repository(self.root, threshold_mib=1.0)
        ranks = [f.severity_rank for f in result.findings]
        self.assertEqual(ranks, sorted(ranks))

        if shutil.which("git") is not None:
            self.assertEqual(result.findings[0].severity, "Critical")
            self.assertEqual(result.findings[0].type, "tracked_env")

        note = generate_review_note(result)
        self.assertTrue(note.suggested_next_action)
        self.assertIn("never", note.scope_disclaimer.lower().replace("without", "never") if "without" in note.scope_disclaimer.lower() else note.scope_disclaimer.lower())

        # JSON report structure
        parsed = json.loads(to_json(result))
        self.assertEqual(parsed["source_kind"], "local")
        self.assertIn("findings", parsed)
        self.assertIn("review_note", parsed)
        self.assertFalse(parsed["checks"]["env_detection"]["contents_read"])

        # CSV report parses cleanly
        rows = list(csv.reader(io.StringIO(to_csv(result))))
        self.assertGreater(len(rows), 1)
        self.assertEqual(rows[0][3], "Severity")

        # HTML report escapes repo/metadata text safely
        from dataclasses import replace
        xss_result = replace(result, metadata=replace(result.metadata, repository_name="demo<script>alert(1)</script>"))
        html_out = to_html(xss_result)
        self.assertNotIn("<script>alert(1)</script>", html_out)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_out)
        self.assertIn("Prioritized Findings", html_out)

        # Plain text includes review note at the top
        text_out = to_text(result)
        self.assertIn("Repository Review Note", text_out)
        self.assertIn("Prioritized findings", text_out)


if __name__ == "__main__":
    unittest.main()
