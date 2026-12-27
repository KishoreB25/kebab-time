"""OpenAI-compatible LLM wrapper with retry/backoff and optional OpenRouter fallback."""

import asyncio
import random
from dataclasses import dataclass, field
from typing import Any, Protocol

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    PermissionDeniedError,
    RateLimitError,
)

from app.config import Settings, get_settings

RETRYABLE_ERRORS = (RateLimitError, APITimeoutError, APIConnectionError, InternalServerError)
# WHY: Quota/limit 403s shouldn't be retried on primary, but should immediately fail over to fallback.
FAILOVER_ONLY_ERRORS = (PermissionDeniedError,)


@dataclass
class LLMToolCall:
    id: str
    name: str
    arguments_json: str
    # Preserves provider metadata (e.g. Gemini 3.x extra_content.google.thought_signature).
    extra_content: dict[str, Any] | None = None


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""
    provider_used: str = "primary"


class LLMClientProtocol(Protocol):
    async def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> LLMResponse: ...


def _parse_openai_response(raw: Any, *, model: str, provider_used: str) -> LLMResponse:
    choice = raw.choices[0].message
    tool_calls = []
    for tc in choice.tool_calls or []:
        raw_tc = tc.model_dump(exclude_none=True) if hasattr(tc, "model_dump") else {}
        tool_calls.append(
            LLMToolCall(
                id=tc.id,
                name=tc.function.name,
                arguments_json=tc.function.arguments or "{}",
                extra_content=raw_tc.get("extra_content"),
            )
        )
    usage = getattr(raw, "usage", None)
    return LLMResponse(
        text=choice.content or "",
        tool_calls=tool_calls,
        input_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
        output_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
        model=model,
        provider_used=provider_used,
    )


class OpenAICompatibleLLMClient:
    """Calls primary LLM with backoff on 429/5xx, falling over to OpenRouter when configured."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        max_retries: int = 2,
        base_backoff_s: float = 0.5,
        primary_client: Any = None,
        fallback_client: Any = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.max_retries = max_retries
        self.base_backoff_s = base_backoff_s
        self._primary = primary_client
        self._fallback = fallback_client

    def _get_primary(self) -> Any:
        if self._primary is None:
            api_key = self.settings.llm_api_key.strip()
            if not api_key or api_key.startswith("replace-"):
                raise RuntimeError("LLM_API_KEY is not configured in .env.local")
            self._primary = AsyncOpenAI(
                base_url=self.settings.llm_base_url,
                api_key=api_key,
                timeout=30.0,
                max_retries=0,
            )
        return self._primary

    def _get_fallback(self) -> Any:
        if self._fallback is None:
            self._fallback = AsyncOpenAI(
                base_url=self.settings.fallback_llm_base_url,
                api_key=self.settings.fallback_llm_api_key.strip(),
                timeout=30.0,
                max_retries=0,
            )
        return self._fallback

    async def _call_with_retry(
        self,
        client: Any,
        *,
        model: str,
        provider_used: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                kwargs: dict[str, Any] = {"model": model, "messages": messages, "temperature": 0.2}
                if tools:
                    kwargs["tools"] = tools
                    kwargs["tool_choice"] = "auto"
                raw = await client.chat.completions.create(**kwargs)
                return _parse_openai_response(raw, model=model, provider_used=provider_used)
            except RETRYABLE_ERRORS as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    delay = self.base_backoff_s * (2**attempt) + random.uniform(0, 0.2)
                    await asyncio.sleep(delay)
        assert last_exc is not None
        raise last_exc

    async def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> LLMResponse:
        try:
            return await self._call_with_retry(
                self._get_primary(),
                model=self.settings.llm_model,
                provider_used="primary",
                messages=messages,
                tools=tools,
            )
        except (*RETRYABLE_ERRORS, *FAILOVER_ONLY_ERRORS):
            if not (self._fallback is not None or self.settings.fallback_llm_enabled):
                raise
            # Automatic fallback (e.g. OpenRouter when primary Gemini hits 429/5xx/timeout/403).
            return await self._call_with_retry(
                self._get_fallback(),
                model=self.settings.fallback_llm_model,
                provider_used="fallback",
                messages=messages,
                tools=tools,
            )
