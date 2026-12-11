import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from checks import review as starter_review
from inventory import collect as starter_collect
from scanner import ONE_MIB, scan_local_repository
from utils import ValidationError
from utils.file_utils import traverse_directory


SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples"


class ScannerModuleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = (Path(self.temp.name) / "project").resolve()
        self.root.mkdir()

    def put(self, relative: str, data: bytes = b"sample") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_empty_directory_does_not_crash(self):
        # Regression for DEVLOG 26 Oct: empty folder previously raised ValueError in max().
        starter_result = starter_review(starter_collect(self.root))
        self.assertEqual(starter_result.size_checks.largest, 0)
        self.assertEqual(starter_result.size_checks.regular_count, 0)

        result = scan_local_repository(self.root)
        self.assertEqual(result.large_files.regular_file_count, 0)
        self.assertEqual(result.large_files.largest_bytes, 0)

    def test_lowercase_licence_is_detected(self):
        # Regression for DEVLOG 6 Nov & samples/messy: lowercase license.md / licence.txt.
        messy_starter = starter_review(starter_collect(SAMPLES_DIR / "messy"))
        self.assertEqual(messy_starter.root_checks.license, Path("license.md"))

        messy_scan = scan_local_repository(SAMPLES_DIR / "messy")
        self.assertTrue(messy_scan.license.present)
        self.assertEqual(messy_scan.license.path, Path("license.md"))

        self.put("LICENCE.txt", b"MIT")
        scan_uk = scan_local_repository(self.root)
        self.assertTrue(scan_uk.license.present)
        self.assertEqual(scan_uk.license.path, Path("LICENCE.txt"))

    def test_regular_files_only_counted_not_directories(self):
        # Regression for DEVLOG 9 Nov: directories must not be counted as checked file entries.
        self.put("nested/deep/app.py", b"print('hi')")
        starter_result = starter_review(starter_collect(self.root))
        self.assertEqual(starter_result.size_checks.candidates, 1)
        self.assertEqual(starter_result.size_checks.regular_count, 1)

        result = scan_local_repository(self.root)
        self.assertEqual(result.large_files.regular_file_count, 1)

    def test_good_repository_with_tests_and_sections(self):
        self.put(
            "README.md",
            b"# Student Project\n## Installation\npip install -r requirements.txt\n## Usage\npython app.py\n",
        )
        self.put("LICENSE", b"MIT License")
        self.put(".gitignore", b".env\n__pycache__/\nvenv/\n*.log\n")
        self.put("app.py", b"print('ok')")
        self.put("tests/test_app.py", b"import unittest\n")

        result = scan_local_repository(self.root)
        self.assertTrue(result.documentation.present)
        self.assertFalse(result.documentation.is_empty)
        self.assertIn("installation", result.documentation.sections_found)
        self.assertIn("usage", result.documentation.sections_found)
        self.assertTrue(result.license.present)
        self.assertTrue(result.gitignore.present)
        self.assertTrue(result.gitignore.ignores_env)
        self.assertIn("__pycache__/", result.gitignore.detected_patterns)
        self.assertTrue(result.tests.has_tests)
        self.assertIn("unittest", result.tests.detected_frameworks)
        self.assertEqual(result.checks_passed, result.total_core_checks)

    def test_configurable_large_file_threshold_and_exclusions(self):
        self.put("data/export.csv", b"x" * (600 * 1024))
        self.put("venv/lib/big.bin", b"y" * (2 * ONE_MIB))

        default_scan = scan_local_repository(self.root, threshold_mib=1.0)
        self.assertEqual(default_scan.large_files.oversized, ())
        self.assertIn(Path("venv"), default_scan.metadata.excluded_paths)

        strict_scan = scan_local_repository(self.root, threshold_mib=0.5)
        self.assertEqual(len(strict_scan.large_files.oversized), 1)
        self.assertEqual(strict_scan.large_files.oversized[0].relative_path, "data/export.csv")

    def test_invalid_local_paths_raise_validation_error(self):
        with self.assertRaises(ValidationError):
            scan_local_repository(self.root / "does_not_exist")

        file_path = self.put("plain.txt", b"hello")
        with self.assertRaises(ValidationError):
            scan_local_repository(file_path)

    def test_empty_gitignore_is_flagged(self):
        self.put("README.md", b"# App\n")
        self.put("LICENSE", b"MIT")
        self.put(".gitignore", b"")
        self.put("tests/test_ok.py", b"import unittest\n")

        result = scan_local_repository(self.root)
        self.assertTrue(result.gitignore.present)
        self.assertTrue(result.gitignore.is_empty)
        self.assertEqual(result.gitignore.status, "Empty")
        self.assertIn("empty_gitignore", {f.type for f in result.findings})

    def test_permission_error_in_subfolder_is_recorded_without_crashing(self):
        self.put("README.md", b"# App\n")
        restricted = self.root / "restricted"
        restricted.mkdir()

        from utils import file_utils

        real_read_folder = file_utils._read_folder

        def fake_read_folder(folder):
            if folder == restricted:
                raise PermissionError(13, "Access denied")
            return real_read_folder(folder)

        with patch("utils.file_utils._read_folder", side_effect=fake_read_folder):
            result = scan_local_repository(self.root)

        self.assertEqual(len(result.metadata.read_problems), 1)
        self.assertEqual(result.metadata.read_problems[0].relative, Path("restricted"))
        self.assertIn("scan_problem", {f.type for f in result.findings})

    def test_large_directory_structure_respects_max_files_limit(self):
        for idx in range(25):
            self.put(f"pkg/sub_{idx % 5}/file_{idx}.py", b"x = 1\n")

        traversed = traverse_directory(self.root, max_files=10)
        self.assertTrue(traversed.truncated)
        self.assertEqual(len(traversed.files), 10)
        self.assertIn("10 files", traversed.truncation_reason or "")

    def test_xray_categories_and_demo_before_after_samples(self):
        before = scan_local_repository(SAMPLES_DIR / "demo_before")
        after = scan_local_repository(SAMPLES_DIR / "demo_after")

        self.assertGreater(before.xray.total_files, 0)
        self.assertGreater(before.xray.total_folders, 0)
        self.assertEqual(before.xray.categories["Source code"], 2)
        self.assertEqual(before.xray.categories["Configuration"], 2)  # .env + requirements.txt
        self.assertEqual(before.xray.categories["Other"], 1)  # large_dataset.zip
        self.assertIn("large_file", {f.type for f in before.findings})
        self.assertIn("env_file", {f.type for f in before.findings})

        self.assertEqual(after.xray.categories["Tests"], 1)
        self.assertEqual(after.checks_passed, after.total_core_checks)
        self.assertEqual(after.count_by_severity("High"), 0)

    def test_cleanup_advisor_identifies_bloat_temp_and_junk_without_deleting(self):
        self.put("README.md", b"# App\n")
        self.put("debug.log", b"line 1\n")
        self.put(".DS_Store", b"junk")
        self.put("temp/scratch.txt", b"tmp")
        self.put("__pycache__/app.cpython-314.pyc", b"bytecode")

        result = scan_local_repository(self.root)
        paths = {item.path for item in result.cleanup_suggestions}
        self.assertIn("debug.log", paths)
        self.assertIn(".DS_Store", paths)
        self.assertIn("temp/scratch.txt", paths)
        self.assertIn("__pycache__/", paths)
        # Advisory only: files still exist on disk untouched
        self.assertTrue((self.root / "debug.log").exists())
        self.assertTrue((self.root / ".DS_Store").exists())


if __name__ == "__main__":
    unittest.main()
