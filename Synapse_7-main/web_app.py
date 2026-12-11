"""Lightweight web server for the Repo Health Checker dashboard (stdlib only)."""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

sys.dont_write_bytecode = True

from reports import build_report_dict, to_csv, to_html, to_json, to_text
from scanner import scan_github_repository, scan_local_repository
from utils import GitHubApiError, ValidationError, validate_threshold_mib


PROJECT_ROOT = Path(__file__).resolve().parent
WEB_DIR = PROJECT_ROOT / "web"
MAX_REQUEST_BYTES = 64 * 1024

_FAVICON_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
    b'<rect width="32" height="32" rx="8" fill="#070508"/>'
    b'<rect x="6" y="6" width="8" height="8" rx="2" fill="#ffd1c7"/>'
    b'<rect x="18" y="6" width="8" height="8" rx="2" fill="#c84b86"/>'
    b'<rect x="6" y="18" width="8" height="8" rx="2" fill="#c84b86"/>'
    b'<rect x="18" y="18" width="8" height="8" rx="2" fill="#ffd1c7"/>'
    b"</svg>"
)


def _resolve_local_target(raw_target: str) -> str:
    cleaned = raw_target.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    if not cleaned:
        return ""
    candidate = Path(cleaned).expanduser()
    if not candidate.is_absolute() and not candidate.exists():
        project_relative = PROJECT_ROOT / candidate
        if project_relative.exists():
            return str(project_relative)
    return cleaned


class RepoHealthHandler(BaseHTTPRequestHandler):
    """HTTP handler serving the web UI and repository scanning API."""

    server_version = "RepoHealthChecker/1.0"

    def log_message(self, format: str, *args: object) -> None:
        # Keep console output concise and never log request bodies or tokens.
        pass

    def _send_bytes(self, status: int, content_type: str, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, status: int, data: dict) -> None:
        body = json.dumps(data, indent=2).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", body)

    def _serve_static(self, rel_path: str) -> None:
        cleaned = rel_path.lstrip("/") or "index.html"
        target = (WEB_DIR / cleaned).resolve()
        try:
            target.relative_to(WEB_DIR.resolve())
        except ValueError:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden path"})
            return

        if not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Asset not found"})
            return

        mime, _ = mimetypes.guess_type(target.name)
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {
            "application/javascript",
            "application/json",
            "text/javascript",
        }:
            content_type = f"{content_type}; charset=utf-8"

        self._send_bytes(HTTPStatus.OK, content_type, target.read_bytes())

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path

        if route == "/favicon.ico":
            self._send_bytes(HTTPStatus.OK, "image/svg+xml", _FAVICON_SVG)
            return

        if route == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return

        if route == "/api/samples":
            samples = [
                {
                    "id": "good",
                    "label": "samples/good",
                    "path": str(PROJECT_ROOT / "samples" / "good"),
                },
                {
                    "id": "bad",
                    "label": "samples/bad",
                    "path": str(PROJECT_ROOT / "samples" / "bad"),
                },
                {
                    "id": "messy",
                    "label": "samples/messy",
                    "path": str(PROJECT_ROOT / "samples" / "messy"),
                },
                {
                    "id": "demo_before",
                    "label": "demo_before",
                    "path": str(PROJECT_ROOT / "samples" / "demo_before"),
                },
                {
                    "id": "demo_after",
                    "label": "demo_after",
                    "path": str(PROJECT_ROOT / "samples" / "demo_after"),
                },
                {
                    "id": "self",
                    "label": "Current Project",
                    "path": str(PROJECT_ROOT),
                },
            ]
            self._send_json(HTTPStatus.OK, {"samples": samples})
            return

        if route in {"/", "/index.html", "/styles.css", "/app.js", "/scene3d.js"}:
            self._serve_static("index.html" if route == "/" else route)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/scan":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length header"})
            return

        if length <= 0 or length > MAX_REQUEST_BYTES:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid or oversized request body"})
            return

        raw_body = self.rfile.read(length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Malformed JSON request"})
            return

        if not isinstance(payload, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object"})
            return

        mode = str(payload.get("mode", "local")).strip().lower()
        raw_target = str(payload.get("target", "")).strip()
        threshold_raw = payload.get("threshold_mib", 1.0)
        token = payload.get("token")
        token_str = str(token).strip() if token else None

        stage_timings_ms: dict[str, float] = {}
        start_time = time.perf_counter()
        last_tick = start_time

        def record_step(step: str, _label: str) -> None:
            nonlocal last_tick
            now = time.perf_counter()
            stage_timings_ms[step] = round((now - last_tick) * 1000.0, 2)
            last_tick = now

        try:
            threshold = validate_threshold_mib(threshold_raw)
            if mode == "github":
                result = scan_github_repository(
                    raw_target,
                    threshold_mib=threshold,
                    token=token_str,
                    progress_callback=record_step,
                )
            elif mode == "local":
                resolved_target = _resolve_local_target(raw_target)
                result = scan_local_repository(
                    resolved_target,
                    threshold_mib=threshold,
                    progress_callback=record_step,
                )
            else:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"Unsupported scan mode '{mode}'. Use 'local' or 'github'."},
                )
                return
        except ValidationError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except GitHubApiError as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return
        except OSError as exc:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": f"Filesystem scan error: {exc.strerror or type(exc).__name__}"},
            )
            return

        total_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        report = build_report_dict(result)
        self._send_json(
            HTTPStatus.OK,
            {
                "report": report,
                "telemetry": {
                    "total_ms": total_ms,
                    "stages_ms": stage_timings_ms,
                },
                "exports": {
                    "json": to_json(result),
                    "csv": to_csv(result),
                    "html": to_html(result),
                    "text": to_text(result, full=True),
                },
            },
        )


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create and bind a ThreadingHTTPServer instance."""
    return ThreadingHTTPServer((host, port), RepoHealthHandler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Repo Health Checker web dashboard.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port number (default: 8000)")
    parser.add_argument("--open", action="store_true", help="Open the dashboard in the default browser")
    args = parser.parse_args(argv)

    server = create_server(args.host, args.port)
    url = f"http://{args.host}:{server.server_port}"
    print(f"Repo Health Checker UI running at {url}", flush=True)
    print("Press Ctrl+C to stop.", flush=True)

    if args.open:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
