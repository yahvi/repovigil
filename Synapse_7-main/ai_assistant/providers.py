"""Modular AI provider abstraction with offline local engine + optional OpenAI SDK."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Callable

from .security import redact_secrets


class AIProviderError(RuntimeError):
    """Base exception for AI provider errors."""


class MissingAPIKeyError(AIProviderError):
    """Raised when an external provider is selected without credentials."""


class ProviderTimeoutError(AIProviderError):
    """Raised when an upstream provider call times out."""


class ProviderRateLimitError(AIProviderError):
    """Raised when an upstream provider enforces a rate limit."""


@dataclass
class ProviderUsage:
    provider: str
    model: str
    requests: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class ProviderResponse:
    content: str
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    streamed_chunks: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseAIProvider:
    """Abstract base class for extensible AI model providers."""

    name: str = "base"

    def __init__(self, model: str) -> None:
        self.model = model
        self.usage = ProviderUsage(provider=self.name, model=model)

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, str]],
        local_fallback_fn: Callable[[], str] | None = None,
        timeout_seconds: float = 30.0,
        max_tokens: int = 1600,
        stream: bool = False,
    ) -> ProviderResponse:
        raise NotImplementedError


class LocalRuleEngineProvider(BaseAIProvider):
    """Deterministic local coding & AST engine — requires zero external AI API keys."""

    name = "local"

    def __init__(self, model: str = "synapse-local-engine-v1") -> None:
        super().__init__(model=model or "synapse-local-engine-v1")

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, str]],
        local_fallback_fn: Callable[[], str] | None = None,
        timeout_seconds: float = 30.0,
        max_tokens: int = 1600,
        stream: bool = False,
    ) -> ProviderResponse:
        text = local_fallback_fn() if local_fallback_fn else "Local coding assistant ready."
        safe_text = redact_secrets(text)
        prompt_tokens = sum(max(1, len(m.get("content", "")) // 4) for m in messages) + max(1, len(system_prompt) // 4)
        completion_tokens = max(1, len(safe_text) // 4)
        total = prompt_tokens + completion_tokens

        self.usage.requests += 1
        self.usage.prompt_tokens += prompt_tokens
        self.usage.completion_tokens += completion_tokens
        self.usage.total_tokens += total

        chunks = _chunk_for_stream(safe_text) if stream else []
        return ProviderResponse(
            content=safe_text,
            provider=self.name,
            model=self.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total,
            streamed_chunks=chunks,
            metadata={"mode": "deterministic-local"},
        )


class OpenAIProvider(BaseAIProvider):
    """Optional OpenAI Python SDK provider configured strictly via server environment variables."""

    name = "openai"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        client: Any | None = None,
    ) -> None:
        resolved_model = (model or os.environ.get("AI_MODEL") or "gpt-4o-mini").strip()
        super().__init__(model=resolved_model)
        self._api_key = (api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", "")).strip()
        self._injected_client = client

    def _get_client(self, timeout_seconds: float) -> Any:
        if self._injected_client is not None:
            return self._injected_client
        if not self._api_key:
            raise MissingAPIKeyError(
                "OPENAI_API_KEY is not configured on the server. Set OPENAI_API_KEY or switch AI_PROVIDER=local."
            )
        try:
            import openai  # Lazy import so base SYNAPSE runs cleanly without openai installed
        except ImportError as exc:
            raise AIProviderError(
                "The 'openai' Python package is not installed. Run `pip install openai` or use AI_PROVIDER=local."
            ) from exc

        return openai.OpenAI(api_key=self._api_key, timeout=timeout_seconds)

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, str]],
        local_fallback_fn: Callable[[], str] | None = None,
        timeout_seconds: float = 30.0,
        max_tokens: int = 1600,
        stream: bool = False,
    ) -> ProviderResponse:
        client = self._get_client(timeout_seconds)
        api_messages = [{"role": "system", "content": system_prompt}, *messages]

        try:
            if stream:
                chunks: list[str] = []
                stream_resp = client.chat.completions.create(
                    model=self.model,
                    messages=api_messages,
                    max_tokens=max_tokens,
                    timeout=timeout_seconds,
                    stream=True,
                )
                for event in stream_resp:
                    choices = getattr(event, "choices", None) or []
                    if not choices:
                        continue
                    delta = getattr(choices[0], "delta", None)
                    piece = getattr(delta, "content", None)
                    if piece:
                        chunks.append(str(piece))
                content = redact_secrets("".join(chunks))
                prompt_tokens = sum(max(1, len(m.get("content", "")) // 4) for m in api_messages)
                completion_tokens = max(1, len(content) // 4)
                total = prompt_tokens + completion_tokens
                self.usage.requests += 1
                self.usage.prompt_tokens += prompt_tokens
                self.usage.completion_tokens += completion_tokens
                self.usage.total_tokens += total
                return ProviderResponse(
                    content=content,
                    provider=self.name,
                    model=self.model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total,
                    streamed_chunks=chunks,
                    metadata={"streamed": True},
                )

            completion = client.chat.completions.create(
                model=self.model,
                messages=api_messages,
                max_tokens=max_tokens,
                timeout=timeout_seconds,
            )
        except MissingAPIKeyError:
            raise
        except Exception as exc:
            err_name = type(exc).__name__.lower()
            err_msg = redact_secrets(str(exc))
            if "timeout" in err_name or isinstance(exc, TimeoutError):
                raise ProviderTimeoutError(f"OpenAI request timed out: {err_msg}") from exc
            if "ratelimit" in err_name or "429" in err_msg:
                raise ProviderRateLimitError(f"OpenAI rate limit reached: {err_msg}") from exc
            raise AIProviderError(f"OpenAI provider error: {err_msg}") from exc

        choices = getattr(completion, "choices", None) or []
        raw_content = ""
        if choices:
            msg_obj = getattr(choices[0], "message", None)
            raw_content = getattr(msg_obj, "content", "") or ""
        safe_content = redact_secrets(raw_content)

        usage_obj = getattr(completion, "usage", None)
        prompt_tokens = int(getattr(usage_obj, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(usage_obj, "completion_tokens", 0) or 0)
        total_tokens = int(getattr(usage_obj, "total_tokens", prompt_tokens + completion_tokens) or 0)

        self.usage.requests += 1
        self.usage.prompt_tokens += prompt_tokens
        self.usage.completion_tokens += completion_tokens
        self.usage.total_tokens += total_tokens

        return ProviderResponse(
            content=safe_content,
            provider=self.name,
            model=self.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            metadata={"streamed": False},
        )


def _chunk_for_stream(text: str, chunk_size: int = 80) -> list[str]:
    if not text:
        return []
    return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]


def create_provider(
    provider_name: str | None = None,
    *,
    model: str | None = None,
    api_key: str | None = None,
    openai_client: Any | None = None,
    strict: bool = False,
) -> BaseAIProvider:
    """Factory creating the configured provider without exposing secrets."""
    resolved_provider = (provider_name or os.environ.get("AI_PROVIDER") or "local").strip().lower()
    resolved_model = (model or os.environ.get("AI_MODEL") or "").strip()

    if resolved_provider == "openai":
        resolved_key = (api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", "")).strip()
        if not resolved_key and openai_client is None:
            if strict:
                raise MissingAPIKeyError(
                    "OPENAI_API_KEY is missing. Set OPENAI_API_KEY on the server or use AI_PROVIDER=local."
                )
            return LocalRuleEngineProvider(model=resolved_model or "synapse-local-engine-v1")
        return OpenAIProvider(api_key=resolved_key, model=resolved_model or "gpt-4o-mini", client=openai_client)

    return LocalRuleEngineProvider(model=resolved_model or "synapse-local-engine-v1")
