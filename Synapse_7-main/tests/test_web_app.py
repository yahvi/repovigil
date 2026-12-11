import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from web_app import create_server


SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples"


class WebAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_port
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def _get(self, path: str) -> tuple[int, str, bytes]:
        with urllib.request.urlopen(f"{self.base_url}{path}", timeout=5) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()

    def _post_json(self, path: str, payload: dict) -> tuple[int, dict]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            with err:
                return err.code, json.loads(err.read().decode("utf-8"))

    def test_static_assets_and_samples(self):
        status, ctype, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"RepoHealth", body)
        self.assertIn(b"aurora-3d-canvas", body)
        self.assertIn(b"view-errors", body)
        self.assertIn(b"view-security", body)
        self.assertIn(b"view-fixes", body)
        self.assertIn(b"view-xray", body)
        self.assertIn(b"view-demo", body)
        self.assertIn(b"view-about", body)
        self.assertIn(b"view-account", body)
        self.assertIn(b"theme-toggle-btn", body)
        self.assertIn(b"auth-github-btn", body)
        self.assertIn(b"auth-google-btn", body)
        self.assertIn(b"auth-phone", body)

        status_css, ctype_css, _ = self._get("/styles.css")
        self.assertEqual(status_css, 200)
        self.assertIn("text/css", ctype_css)

        status_js, _, _ = self._get("/app.js")
        self.assertEqual(status_js, 200)

        status_3d, _, _ = self._get("/scene3d.js")
        self.assertEqual(status_3d, 200)

        status_fav, ctype_fav, _ = self._get("/favicon.ico")
        self.assertEqual(status_fav, 200)
        self.assertIn("image/svg+xml", ctype_fav)

        status_samples, _, raw_samples = self._get("/api/samples")
        self.assertEqual(status_samples, 200)
        samples_data = json.loads(raw_samples.decode("utf-8"))
        self.assertEqual(len(samples_data["samples"]), 6)

    def test_scan_local_endpoint_returns_real_findings_telemetry_and_exports(self):
        status, payload = self._post_json(
            "/api/scan",
            {
                "mode": "local",
                "target": f'"{SAMPLES_DIR / "bad"}"',
                "threshold_mib": 1.0,
            },
        )
        self.assertEqual(status, 200)
        report = payload["report"]
        self.assertEqual(report["repository"], "bad")
        self.assertIn("xray", report)
        self.assertIn("cleanup_suggestions", report)
        self.assertGreater(report["xray"]["total_files"], 0)
        self.assertFalse(report["checks"]["env_detection"]["contents_read"])
        self.assertIn("local/.env", report["checks"]["git_tracking"]["on_disk_only"])
        self.assertIn("telemetry", payload)
        self.assertIn("total_ms", payload["telemetry"])
        self.assertIn("stages_ms", payload["telemetry"])
        self.assertIn("json", payload["exports"])
        self.assertIn("csv", payload["exports"])
        self.assertIn("html", payload["exports"])
        self.assertIn("text", payload["exports"])

    def test_scan_relative_sample_path_resolves(self):
        status, payload = self._post_json(
            "/api/scan",
            {
                "mode": "local",
                "target": "samples/good",
                "threshold_mib": 1.0,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["report"]["repository"], "good")

    def test_invalid_inputs_return_400(self):
        status_bad_path, err_path = self._post_json(
            "/api/scan",
            {"mode": "local", "target": str(SAMPLES_DIR / "does_not_exist")},
        )
        self.assertEqual(status_bad_path, 400)
        self.assertIn("Folder not found", err_path["error"])

        status_bad_mode, err_mode = self._post_json(
            "/api/scan",
            {"mode": "ftp", "target": "anything"},
        )
        self.assertEqual(status_bad_mode, 400)
        self.assertIn("Unsupported scan mode", err_mode["error"])


if __name__ == "__main__":
    unittest.main()
