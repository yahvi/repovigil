import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reports import to_json, to_text
from scanner import scan_local_repository


class EnvAndGitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = (Path(self.temp.name) / "env_repo").resolve()
        self.root.mkdir()

    def put(self, relative: str, data: bytes = b"") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_env_variants_detected_without_reading_contents_and_templates_excluded(self):
        secret_marker = b"SUPER_SECRET_TOKEN_DO_NOT_READ=xyz123"
        self.put(".env", secret_marker)
        self.put("config/.env.production", b"DB_PASS=dummy")
        self.put(".env.example", b"DB_PASS=changeme")

        result = scan_local_repository(self.root)
        self.assertEqual(
            result.env_detection.sensitive_paths,
            (Path(".env"), Path("config/.env.production")),
        )
        self.assertEqual(result.env_detection.template_paths, (Path(".env.example"),))

        text_out = to_text(result, full=True)
        json_out = to_json(result)
        self.assertNotIn("SUPER_SECRET_TOKEN_DO_NOT_READ", text_out)
        self.assertNotIn("SUPER_SECRET_TOKEN_DO_NOT_READ", json_out)
        self.assertNotIn("xyz123", json_out)

    def test_template_only_is_info_not_sensitive(self):
        self.put("README.md", b"# App\n")
        self.put("LICENSE", b"MIT")
        self.put(".gitignore", b".env\n")
        self.put(".env.example", b"API_KEY=placeholder\n")
        self.put("tests/test_ok.py", b"import unittest\n")

        result = scan_local_repository(self.root)
        self.assertEqual(result.env_detection.sensitive_paths, ())
        self.assertEqual(result.count_by_severity("Critical"), 0)
        self.assertEqual(result.count_by_severity("High"), 0)
        self.assertEqual([f.type for f in result.findings], ["env_template_only"])

    @unittest.skipIf(shutil.which("git") is None, "git executable is not installed")
    def test_git_tracked_vs_ignored_local_env(self):
        self.put("README.md", b"# Repo\n")
        self.put(".gitignore", b".env.local\n")
        self.put(".env", b"DUMMY_COMMITTED=1\n")
        self.put(".env.local", b"DUMMY_LOCAL=1\n")

        for args in (
            ["init", "-q"],
            ["add", "README.md", ".gitignore", ".env"],
            ["-c", "user.name=Tester", "-c", "user.email=tester@example.invalid", "commit", "-qm", "init"],
        ):
            subprocess.run(["git", "-C", os.fspath(self.root), *args], check=True)

        result = scan_local_repository(self.root)
        self.assertTrue(result.git_tracking.available)
        self.assertEqual(result.git_tracking.tracked_and_on_disk, (Path(".env"),))
        self.assertEqual(result.git_tracking.on_disk_only, (Path(".env.local"),))

        severities = {f.type: f.severity for f in result.findings}
        self.assertEqual(severities["tracked_env"], "Critical")
        self.assertEqual(severities["env_file"], "High")


if __name__ == "__main__":
    unittest.main()
