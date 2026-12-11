"""SYNAPSE AI Full-Stack Coding Assistant package."""

from .chatbot import CodingAssistant
from .conversation_manager import ConversationManager
from .language_detector import (
    BACKEND_FRAMEWORKS,
    DATABASES,
    MOBILE_FRAMEWORKS,
    PROGRAMMING_LANGUAGES,
    WEB_TECHNOLOGIES,
    DetectionResult,
    detect_tech_context,
    normalize_language,
)
from .prompts import DEVELOPMENT_MODES, get_mode
from .providers import (
    AIProviderError,
    BaseAIProvider,
    LocalRuleEngineProvider,
    MissingAPIKeyError,
    OpenAIProvider,
    ProviderRateLimitError,
    ProviderTimeoutError,
    create_provider,
)
from .security import (
    AssistantValidationError,
    SlidingWindowRateLimiter,
    detect_prompt_injection,
    redact_secrets,
    validate_text_input,
    validate_uploaded_source,
)

__all__ = [
    "AIProviderError",
    "AssistantValidationError",
    "BACKEND_FRAMEWORKS",
    "BaseAIProvider",
    "CodingAssistant",
    "ConversationManager",
    "DATABASES",
    "DEVELOPMENT_MODES",
    "DetectionResult",
    "LocalRuleEngineProvider",
    "MOBILE_FRAMEWORKS",
    "MissingAPIKeyError",
    "OpenAIProvider",
    "PROGRAMMING_LANGUAGES",
    "ProviderRateLimitError",
    "ProviderTimeoutError",
    "SlidingWindowRateLimiter",
    "WEB_TECHNOLOGIES",
    "create_provider",
    "detect_prompt_injection",
    "detect_tech_context",
    "get_mode",
    "normalize_language",
    "redact_secrets",
    "validate_text_input",
    "validate_uploaded_source",
]
