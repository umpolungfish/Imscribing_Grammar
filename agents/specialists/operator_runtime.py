"""Shared runtime primitives for specialist operators.

The prompt dispatcher uses ContextVar rather than temporarily replacing a module
global on every run. Concurrent specialist runs therefore see their own prompt.
"""
from __future__ import annotations

from contextvars import ContextVar
from typing import Any

from true_agentic_agent import TrueAgenticAgent
from session_db import get_session_db

_ACTIVE_PROMPT: ContextVar[str | None] = ContextVar("operator_system_prompt", default=None)


def _install_prompt_dispatcher() -> None:
    """Install one context-aware dispatcher; safe to call from every wrapper."""
    import true_agentic_agent as taa

    current = taa._load_system_prompt
    if getattr(current, "__operator_context_dispatcher__", False):
        return

    original = current

    def dispatch() -> str:
        prompt = _ACTIVE_PROMPT.get()
        return prompt if prompt is not None else original()

    dispatch.__operator_context_dispatcher__ = True  # type: ignore[attr-defined]
    dispatch.__wrapped__ = original  # type: ignore[attr-defined]
    taa._load_system_prompt = dispatch


_install_prompt_dispatcher()


class SpecialistOperator(TrueAgenticAgent):
    """Base class for prompt-specialized TrueAgenticAgent operators."""

    specialist_prompt: str = ""
    prompt_riders: tuple[str, ...] = ()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if not self.specialist_prompt:
            raise TypeError(f"{type(self).__name__} must define specialist_prompt")
        self._custom_system_prompt = self.specialist_prompt + "".join(self.prompt_riders)
        self._session_id: str | None = None

    async def run(self, task: str) -> str:
        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must be a non-empty string")
        token = _ACTIVE_PROMPT.set(self._custom_system_prompt)
        try:
            return await super().run(task)
        finally:
            _ACTIVE_PROMPT.reset(token)

    def save_session(
        self, task: str, tags: list[str] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> str:
        if not task or not task.strip():
            raise ValueError("session task must be a non-empty string")
        sid = get_session_db().save(self, task, tags=tags, extra=extra)
        self._session_id = sid
        return sid

    @staticmethod
    def load_session(session_id: str):
        if not session_id or not session_id.strip():
            raise ValueError("session_id must be a non-empty string")
        return get_session_db().load(session_id)

    @staticmethod
    def list_sessions(limit: int = 20):
        if limit < 1:
            raise ValueError("limit must be >= 1")
        return get_session_db().list_sessions(limit=limit)
