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
import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True

from ai_assistant import (
    AIProviderError,
    AssistantValidationError,
    CodingAssistant,
    MissingAPIKeyError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    SlidingWindowRateLimiter,
)
from reports import build_report_dict, to_csv, to_html, to_json, to_text
from scanner import scan_github_repository, scan_local_repository, scan_snapshot_repository
from utils import GitHubApiError, ValidationError, validate_threshold_mib


PROJECT_ROOT = Path(__file__).resolve().parent
WEB_DIR = PROJECT_ROOT / "web"
MAX_REQUEST_BYTES = 2 * 1024 * 1024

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

    def _cors_origin(self) -> str:
        raw_cfg = os.environ.get("SYNAPSE_CORS_ORIGIN", "http://127.0.0.1:8000").strip()
        allowed_list = [o.strip().rstrip("/") for o in raw_cfg.split(",") if o.strip()]
        default_origin = allowed_list[0] if allowed_list else "http://127.0.0.1:8000"
        req_origin = (self.headers.get("Origin") or "").strip().rstrip("/")
        if not req_origin:
            return default_origin
        if "*" in allowed_list:
            return req_origin
        allow_vercel = os.environ.get("SYNAPSE_ALLOW_VERCEL_PREVIEWS", "").strip().lower() in {"1", "true", "yes"}
        allowed_exact = {
            *allowed_list,
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        }
        if (
            req_origin in allowed_exact
            or req_origin.startswith(("chrome-extension://", "extension://", "moz-extension://"))
            or (allow_vercel and req_origin.startswith("https://") and req_origin.endswith(".vercel.app"))
        ):
            return req_origin
        return default_origin

    def _get_assistant(self) -> CodingAssistant:
        assistant = getattr(self.server, "assistant", None)
        if assistant is None:
            assistant = CodingAssistant()
            self.server.assistant = assistant  # type: ignore[attr-defined]
        return assistant

    def _get_rate_limiter(self) -> SlidingWindowRateLimiter:
        limiter = getattr(self.server, "rate_limiter", None)
        if limiter is None:
            limiter = SlidingWindowRateLimiter(max_requests=90, window_seconds=60.0)
            self.server.rate_limiter = limiter  # type: ignore[attr-defined]
        return limiter

    def _send_bytes(self, status: int, content_type: str, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", self._cors_origin())
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()
        self.wfile.write(payload)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", self._cors_origin())
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _read_json_body(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length header"})
            return None

        if length <= 0 or length > MAX_REQUEST_BYTES:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid or oversized request body"})
            return None

        raw_body = self.rfile.read(length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Malformed JSON request"})
            return None

        if not isinstance(payload, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object"})
            return None
        return payload

    def _handle_assistant_call(self, fn) -> None:
        client_ip = self.client_address[0] if self.client_address else "local"
        if not self._get_rate_limiter().allow(client_ip):
            self._send_json(
                HTTPStatus.TOO_MANY_REQUESTS,
                {"error": "Rate limit exceeded. Please wait briefly before sending more requests."},
            )
            return
        try:
            result = fn()
        except AssistantValidationError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except ValidationError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except MissingAPIKeyError as exc:
            self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)})
            return
        except ProviderTimeoutError as exc:
            self._send_json(HTTPStatus.GATEWAY_TIMEOUT, {"error": str(exc)})
            return
        except ProviderRateLimitError as exc:
            self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": str(exc)})
            return
        except (AIProviderError, GitHubApiError) as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return
        self._send_json(HTTPStatus.OK, result)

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
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "runtime": "render" if os.environ.get("RENDER") else "local",
                },
            )
            return

        if route == "/api/assistant/capabilities":
            self._send_json(HTTPStatus.OK, self._get_assistant().list_capabilities())
            return

        if route == "/api/chat/history":
            qs = parse_qs(parsed.query)
            conv_id = (qs.get("conversation_id") or [None])[0]
            self._send_json(HTTPStatus.OK, self._get_assistant().conversations.get_history(conv_id))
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

        if route in {"/", "/index.html", "/styles.css", "/config.js", "/app.js", "/scene3d.js"}:
            self._serve_static("index.html" if route == "/" else route)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/chat/history":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
            return
        qs = parse_qs(parsed.query)
        conv_id = (qs.get("conversation_id") or [None])[0]
        result = self._get_assistant().conversations.clear_history(conv_id)
        self._send_json(HTTPStatus.OK, result)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path
        payload = self._read_json_body()
        if payload is None:
            return

        assistant = self._get_assistant()

        if route == "/api/chat":
            self._handle_assistant_call(
                lambda: assistant.chat(
                    message=str(payload.get("message", "")),
                    conversation_id=payload.get("conversation_id"),
                    mode=payload.get("mode"),
                    language=payload.get("language"),
                    code=str(payload.get("code", "") or ""),
                    filename=payload.get("filename"),
                    repo_context=payload.get("repo_context"),
                    report_dict=payload.get("report_dict"),
                    stream=bool(payload.get("stream", False)),
                )
            )
            return

        if route == "/api/code/generate":
            self._handle_assistant_call(
                lambda: assistant.generate_code(
                    prompt=str(payload.get("prompt") or payload.get("message") or ""),
                    language=payload.get("language"),
                    mode=str(payload.get("mode") or "general"),
                    conversation_id=payload.get("conversation_id"),
                )
            )
            return

        if route == "/api/code/explain":
            self._handle_assistant_call(
                lambda: assistant.explain_code(
                    code=str(payload.get("code", "") or ""),
                    language=payload.get("language"),
                    filename=payload.get("filename"),
                    line_by_line=bool(payload.get("line_by_line", True)),
                    conversation_id=payload.get("conversation_id"),
                )
            )
            return

        if route == "/api/code/debug":
            self._handle_assistant_call(
                lambda: assistant.debug_code(
                    code=str(payload.get("code", "") or ""),
                    error_message=str(payload.get("error_message", "") or ""),
                    language=payload.get("language"),
                    filename=payload.get("filename"),
                    conversation_id=payload.get("conversation_id"),
                )
            )
            return

        if route == "/api/code/review":
            self._handle_assistant_call(
                lambda: assistant.review_code(
                    code=str(payload.get("code", "") or ""),
                    language=payload.get("language"),
                    filename=payload.get("filename"),
                    conversation_id=payload.get("conversation_id"),
                )
            )
            return

        if route == "/api/api-assistant/generate":
            self._handle_assistant_call(
                lambda: assistant.generate_api(
                    prompt=str(payload.get("prompt") or payload.get("message") or ""),
                    framework=payload.get("framework"),
                    language=payload.get("language"),
                    conversation_id=payload.get("conversation_id"),
                )
            )
            return

        if route == "/api/project/analyze":
            def _run_project_analysis():
                scan_mode = str(payload.get("mode", "local")).strip().lower()
                raw_target = str(payload.get("target", "")).strip()
                resolved = _resolve_local_target(raw_target) if scan_mode != "github" else raw_target
                threshold = validate_threshold_mib(payload.get("threshold_mib", 1.0))
                tok = payload.get("token")
                return assistant.analyze_project(
                    target=resolved,
                    mode=scan_mode,
                    threshold_mib=threshold,
                    token=str(tok).strip() if tok else None,
                    conversation_id=payload.get("conversation_id"),
                    question=payload.get("question"),
                )

            self._handle_assistant_call(_run_project_analysis)
            return

        if route != "/api/scan":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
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
            elif mode == "snapshot":
                snapshot = payload.get("snapshot")
                if not isinstance(snapshot, dict):
                    raise ValidationError("Provide a valid folder snapshot object.")
                result = scan_snapshot_repository(
                    repository_name=str(snapshot.get("repository") or raw_target or "selected-folder"),
                    raw_entries=snapshot.get("entries") or [],
                    threshold_mib=threshold,
                    excluded_paths=snapshot.get("excluded_paths") or (),
                    readme_text=snapshot.get("readme_text"),
                    gitignore_text=snapshot.get("gitignore_text"),
                    truncated=bool(snapshot.get("truncated", False)),
                    truncation_reason=snapshot.get("truncation_reason"),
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
                    {"error": f"Unsupported scan mode '{mode}'. Use 'local', 'github', or 'snapshot'."},
                )
                return
        except ValidationError as exc:
            err_msg = str(exc)
            if (
                mode == "local"
                and err_msg.startswith("Folder not found:")
                and (os.environ.get("RENDER") or os.name != "nt")
                and (len(raw_target) >= 3 and raw_target[1:3] in {":\\", ":/"} or raw_target.startswith("/Users/"))
            ):
                err_msg = (
                    f"{err_msg}. Note: The cloud Render backend cannot directly read paths on your personal computer. "
                    "Click 'Browse Folder' next to the input box to select that local folder safely from your browser "
                    "(only paths, sizes, README/.gitignore headers are inspected — never .env contents)."
                )
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": err_msg})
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
    env_port = os.environ.get("PORT", "").strip()
    try:
        default_port = int(env_port) if env_port else 8000
    except ValueError:
        default_port = 8000
    default_host = os.environ.get("HOST") or ("0.0.0.0" if env_port or os.environ.get("RENDER") else "127.0.0.1")

    parser = argparse.ArgumentParser(description="Run the Repo Health Checker web dashboard.")
    parser.add_argument("--host", default=default_host, help=f"Bind address (default: {default_host})")
    parser.add_argument("--port", type=int, default=default_port, help=f"Port number (default: {default_port})")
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
