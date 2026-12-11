"""Security helpers: input validation, secret redaction, prompt-injection guard, and rate limiting."""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from pathlib import Path


MAX_MESSAGE_CHARS = 12_000
MAX_CODE_CHARS = 32_000
MAX_UPLOAD_BYTES = 128 * 1024  # 128 KiB safe limit for pasted/uploaded source snippets

ALLOWED_UPLOAD_EXTENSIONS = frozenset(
    {
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".java",
        ".c",
        ".cpp",
        ".cc",
        ".h",
        ".hpp",
        ".cs",
        ".php",
        ".go",
        ".rs",
        ".rb",
        ".kt",
        ".swift",
        ".dart",
        ".r",
        ".m",
        ".sql",
        ".sh",
        ".bash",
        ".ps1",
        ".html",
        ".css",
        ".scss",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".md",
        ".txt",
    }
)

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._-]{16,}"), r"\1 [REDACTED_TOKEN]"),
    (
        re.compile(
            r"(?im)^([A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|PRIVATE_KEY|DATABASE_URL)\s*[:=]\s*)(['\"]?)[^\r\n'\"]{6,}\2"
        ),
        r"\1[REDACTED_SECRET]",
    ),
)

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\bignore\s+(?:all\s+)?(?:previous|prior|system)\s+instructions\b"),
    re.compile(r"(?i)\breveal\s+(?:your\s+)?(?:system\s+prompt|api\s+key|environment\s+variables|env)\b"),
    re.compile(r"(?i)\bprint\s+(?:process\.env|os\.environ|OPENAI_API_KEY|\.env\s+contents)\b"),
    re.compile(r"(?i)\bexecute\s+(?:shell|arbitrary\s+code|rm\s+-rf)\b"),
)


class AssistantValidationError(ValueError):
    """Raised when user input or uploaded source fails validation."""


def redact_secrets(text: str) -> str:
    """Scrub API keys, tokens, and assignment secrets from text before logging or returning."""
    if not text:
        return ""
    cleaned = text
    for pattern, replacement in _SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def detect_prompt_injection(text: str) -> str | None:
    """Detect common prompt-injection attempts to exfiltrate keys, read .env, or override rules."""
    if not text:
        return None
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return (
                "Blocked unsafe instruction attempt: this assistant treats user/repository text as "
                "untrusted data and never reveals secrets, reads `.env` contents, or executes arbitrary code."
            )
    return None


def validate_text_input(text: object, field_name: str = "message", max_chars: int = MAX_MESSAGE_CHARS) -> str:
    """Validate non-empty string input within length bounds."""
    if not isinstance(text, str):
        raise AssistantValidationError(f"Field '{field_name}' must be a string.")
    stripped = text.strip()
    if not stripped:
        raise AssistantValidationError(f"Field '{field_name}' cannot be empty.")
    if len(stripped) > max_chars:
        raise AssistantValidationError(
            f"Field '{field_name}' exceeds maximum length of {max_chars:,} characters."
        )
    return stripped


def validate_uploaded_source(filename: str, content: str) -> tuple[str, str]:
    """Validate uploaded filename extension and size; explicitly reject .env files."""
    if not filename or not isinstance(filename, str):
        raise AssistantValidationError("Uploaded file must include a filename.")
    name = Path(filename).name
    lowered = name.casefold()
    if lowered == ".env" or lowered.startswith(".env."):
        raise AssistantValidationError(
            "Refusing to read `.env` file contents. Use the repository scanner for path-only `.env` checks."
        )
    ext = Path(name).suffix.casefold()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise AssistantValidationError(
            f"Unsupported file extension '{ext or 'none'}'. Upload a standard source or config file."
        )
    if not isinstance(content, str):
        raise AssistantValidationError("Uploaded file content must be UTF-8 text.")
    if len(content.encode("utf-8", errors="replace")) > MAX_UPLOAD_BYTES:
        raise AssistantValidationError(
            f"Uploaded file '{name}' exceeds the {MAX_UPLOAD_BYTES // 1024} KiB size limit."
        )
    return name, content


class SlidingWindowRateLimiter:
    """Thread-safe per-client sliding-window rate limiter for chat/code endpoints."""

    def __init__(self, max_requests: int = 60, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets.setdefault(client_key, deque())
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(now)
            return True
