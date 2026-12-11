"""Thread-safe multi-conversation session manager with bounded history & context tracking."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class ChatMessage:
    role: str  # "user" or "assistant"
    content: str
    timestamp_utc: str = field(default_factory=_utc_now_iso)
    mode: str = "general"
    language: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp_utc": self.timestamp_utc,
            "mode": self.mode,
            "language": self.language,
            "metadata": dict(self.metadata),
        }


@dataclass
class ConversationSession:
    conversation_id: str
    title: str = "New Conversation"
    created_at_utc: str = field(default_factory=_utc_now_iso)
    updated_at_utc: str = field(default_factory=_utc_now_iso)
    mode: str = "general"
    preferred_language: str | None = None
    last_topic: str = ""
    last_code: str = ""
    last_framework: str | None = None
    last_database: str | None = None
    repo_context: dict[str, Any] | None = None
    messages: list[ChatMessage] = field(default_factory=list)

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "conversation_id": self.conversation_id,
            "title": self.title,
            "mode": self.mode,
            "preferred_language": self.preferred_language,
            "message_count": len(self.messages),
            "has_repo_context": self.repo_context is not None,
            "repo_name": (self.repo_context or {}).get("repository"),
            "created_at_utc": self.created_at_utc,
            "updated_at_utc": self.updated_at_utc,
        }


class ConversationManager:
    """In-memory bounded conversation store for server-side chat sessions."""

    def __init__(
        self,
        *,
        max_sessions: int = 50,
        max_messages_per_session: int = 40,
        max_context_chars: int = 16000,
    ) -> None:
        self._lock = threading.RLock()
        self._sessions: dict[str, ConversationSession] = {}
        self._max_sessions = max_sessions
        self._max_messages = max_messages_per_session
        self._max_context_chars = max_context_chars

    def get_or_create(self, conversation_id: str | None = None) -> ConversationSession:
        with self._lock:
            cid = (conversation_id or "").strip()
            if cid and cid in self._sessions:
                return self._sessions[cid]
            new_cid = cid or f"conv-{uuid.uuid4().hex[:10]}"
            if len(self._sessions) >= self._max_sessions:
                oldest_key = min(self._sessions, key=lambda k: self._sessions[k].updated_at_utc)
                del self._sessions[oldest_key]
            session = ConversationSession(conversation_id=new_cid)
            self._sessions[new_cid] = session
            return session

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        *,
        mode: str = "general",
        language: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ChatMessage:
        with self._lock:
            session = self.get_or_create(conversation_id)
            msg = ChatMessage(
                role=role,
                content=content,
                mode=mode,
                language=language,
                metadata=metadata or {},
            )
            session.messages.append(msg)
            if len(session.messages) > self._max_messages:
                session.messages = session.messages[-self._max_messages :]
            session.updated_at_utc = _utc_now_iso()
            if role == "user" and session.title == "New Conversation":
                snippet = " ".join(content.strip().split())[:52]
                if snippet:
                    session.title = snippet + ("..." if len(content.strip()) > 52 else "")
            return msg

    def build_model_messages(self, conversation_id: str) -> list[dict[str, str]]:
        """Return bounded role/content messages for LLM context windows."""
        with self._lock:
            session = self.get_or_create(conversation_id)
            selected: list[dict[str, str]] = []
            char_budget = self._max_context_chars
            for msg in reversed(session.messages[-16:]):
                cost = len(msg.content)
                if selected and char_budget - cost < 0:
                    break
                selected.append({"role": msg.role, "content": msg.content[:4000]})
                char_budget -= cost
            selected.reverse()
            return selected

    def get_history(self, conversation_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            if conversation_id:
                session = self._sessions.get(conversation_id)
                if not session:
                    return {
                        "conversation_id": conversation_id,
                        "messages": [],
                        "sessions": self.list_sessions(),
                    }
                return {
                    **session.to_summary_dict(),
                    "messages": [m.to_dict() for m in session.messages],
                    "sessions": self.list_sessions(),
                }
            sessions = self.list_sessions()
            latest_messages: list[dict[str, Any]] = []
            latest_id: str | None = None
            if sessions:
                latest_id = sessions[0]["conversation_id"]
                latest_messages = [m.to_dict() for m in self._sessions[latest_id].messages]
            return {
                "conversation_id": latest_id,
                "messages": latest_messages,
                "sessions": sessions,
            }

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            ordered = sorted(
                self._sessions.values(),
                key=lambda s: s.updated_at_utc,
                reverse=True,
            )
            return [s.to_summary_dict() for s in ordered]

    def clear_history(self, conversation_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            if conversation_id:
                removed = self._sessions.pop(conversation_id, None) is not None
                return {
                    "cleared": removed,
                    "conversation_id": conversation_id,
                    "remaining_sessions": len(self._sessions),
                }
            count = len(self._sessions)
            self._sessions.clear()
            return {
                "cleared": True,
                "cleared_sessions": count,
                "remaining_sessions": 0,
            }
