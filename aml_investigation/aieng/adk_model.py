"""Custom ADK model adapter for the project's OpenAI-compatible LLM proxy.

Handles model construction, request/response normalization for Fuelix/Gemini
tool calls, retry and rate-limit behavior, and async HTTP client management.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
from functools import cached_property
from typing import Any, Generator

from aieng.configs import Configs
from aieng.llm_proxy_config import backend_agent_llm_headers
from google.genai import types
from google.adk.models.apigee_llm import ApigeeLlm, ChatCompletionsResponseHandler, CompletionsHTTPClient
from google.adk.models.llm_response import LlmResponse
import httpx


_TRUE_VALUES = {"1", "true", "yes", "on"}
_THOUGHT_SIGNATURE_SEPARATOR = "__thought__"
_RETRYABLE_HTTP_STATUS_CODES = {408, 429, 500, 502, 503, 504}
_RATE_LIMITERS_BY_LOOP: dict[int, "_LlmRateLimiter"] = {}
logger = logging.getLogger(__name__)


def build_adk_model(model_name: str, configs: Configs) -> ApigeeLlm:
    """Return an ADK model that calls the configured OpenAI-compatible proxy."""
    api_key = configs.openai_api_key.get_secret_value()
    os.environ["GOOGLE_API_KEY"] = api_key
    os.environ["OPENAI_API_KEY"] = api_key
    os.environ["LLM_API_KEY"] = api_key

    return FuelixCompatibleApigeeLlm(
        model=_apigee_openai_model_name(model_name),
        proxy_url=configs.openai_base_url,
        custom_headers=backend_agent_llm_headers(api_key),
        retry_options=types.HttpRetryOptions(
            attempts=_read_int_env("LLM_RETRY_MAX_ATTEMPTS", default=6, minimum=1),
            initial_delay=_read_float_env("LLM_RETRY_INITIAL_DELAY_SEC", default=2.0, minimum=0.0),
            max_delay=_read_float_env("LLM_RETRY_MAX_DELAY_SEC", default=65.0, minimum=1.0),
            exp_base=2.0,
            http_status_codes=sorted(_RETRYABLE_HTTP_STATUS_CODES),
        ),
        api_type=ApigeeLlm.ApiType.CHAT_COMPLETIONS,
    )


def _apigee_openai_model_name(model_name: str) -> str:
    """Normalize a model name to the Apigee OpenAI model path format."""
    if model_name.startswith("apigee/"):
        return model_name
    return f"apigee/openai/{model_name}"


class FuelixCompatibleApigeeLlm(ApigeeLlm):
    """ApigeeLlm variant that preserves Gemini tool-call metadata from Fuelix."""

    @cached_property
    def _completions_http_client(self) -> CompletionsHTTPClient:
        """Build a completions client that applies project-specific request handling."""
        return FuelixCompatibleCompletionsHTTPClient(
            base_url=self._proxy_url,
            headers=self._merge_tracking_headers(self._custom_headers),
            retry_options=self.retry_options,
        )


class FuelixCompatibleCompletionsHTTPClient(CompletionsHTTPClient):
    """OpenAI-compatible client with Fuelix/Gemini response compatibility."""

    def __del__(self) -> None:
        """Skip async cleanup during object destruction to avoid closed-loop errors."""
        # Agent runners close this client explicitly. Avoid scheduling async cleanup
        # from object destruction after the owning event loop has already closed.
        return

    @cached_property
    def _client(self) -> httpx.AsyncClient:
        """Create the shared async HTTP client used for LLM proxy requests."""
        return httpx.AsyncClient(
            base_url=self._base_url,
            headers=self._headers,
            timeout=None,
            follow_redirects=True,
            trust_env=_llm_trust_env(),
        )

    def _construct_payload(self, llm_request, stream: bool) -> dict[str, Any]:
        """Build an OpenAI-style payload and normalize tool-call identifiers."""
        payload = super()._construct_payload(llm_request, stream)
        _normalize_payload_tool_call_ids(payload)
        return payload

    def _parse_response(self, response: dict[str, Any]) -> LlmResponse:
        """Normalize a non-streaming proxy response before ADK parses it."""
        handler = FuelixCompatibleChatCompletionsResponseHandler()
        _normalize_response_tool_calls(response)
        return handler.process_response(response)

    def _parse_streaming_line(
        self,
        line: str,
        accumulator: ChatCompletionsResponseHandler,
    ) -> Generator[LlmResponse]:
        """Parse one streamed SSE line into zero or more normalized ADK responses."""
        chunk = json.loads(line)
        _normalize_response_tool_calls(chunk)
        for response in accumulator.process_chunk(chunk):
            yield response

    async def generate_content_async(self, llm_request, stream: bool):
        """Send a completion request, with optional streaming, through the proxy."""
        payload = self._construct_payload(llm_request, stream)
        headers = self._headers.copy()
        headers["Content-Type"] = "application/json"
        url = self._base_url
        if not url:
            raise ValueError("Base URL is not set.")
        if not url.endswith("/chat/completions"):
            url = f"{url.rstrip('/')}/chat/completions"

        if stream:
            async for response in self._stream_with_project_retry(url, payload, headers):
                yield response
            return

        response = await self._post_with_project_retry(url, payload, headers)
        yield self._parse_response(response.json())

    async def _post_with_project_retry(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> httpx.Response:
        """POST a non-streaming request with project retry and rate-limit behavior."""
        max_attempts = _read_int_env("LLM_RETRY_MAX_ATTEMPTS", default=6, minimum=1)
        for attempt in range(1, max_attempts + 1):
            try:
                async with _llm_rate_limiter():
                    response = await self._client.post(url, json=payload, headers=headers)
                    response.raise_for_status()
                    return response
            except httpx.HTTPStatusError as exc:
                if not _should_retry_http_error(exc, attempt=attempt, max_attempts=max_attempts):
                    raise
                await _sleep_before_retry(exc, attempt=attempt, max_attempts=max_attempts)
            except httpx.NetworkError as exc:
                if attempt >= max_attempts:
                    raise
                await _sleep_before_retry(exc, attempt=attempt, max_attempts=max_attempts)

        raise RuntimeError("LLM proxy request failed unexpectedly without a response.")

    async def _stream_with_project_retry(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str],
    ):
        """Stream a proxy response with retry handling for transient failures."""
        max_attempts = _read_int_env("LLM_RETRY_MAX_ATTEMPTS", default=6, minimum=1)
        for attempt in range(1, max_attempts + 1):
            accumulator = FuelixCompatibleChatCompletionsResponseHandler()
            try:
                async with _llm_rate_limiter():
                    async with self._client.stream("POST", url, json=payload, headers=headers) as resp:
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if not line:
                                continue
                            line = line.strip()
                            if line.startswith("data:"):
                                line = line.removeprefix("data:")
                            line = line.lstrip()
                            if line == "[DONE]":
                                return
                            try:
                                for response in self._parse_streaming_line(line, accumulator):
                                    yield response
                            except json.JSONDecodeError:
                                continue
                    return
            except httpx.HTTPStatusError as exc:
                if not _should_retry_http_error(exc, attempt=attempt, max_attempts=max_attempts):
                    raise
                await _sleep_before_retry(exc, attempt=attempt, max_attempts=max_attempts)
            except httpx.NetworkError:
                if attempt >= max_attempts:
                    raise
                await _sleep_before_retry(None, attempt=attempt, max_attempts=max_attempts)


class FuelixCompatibleChatCompletionsResponseHandler(ChatCompletionsResponseHandler):
    """Read Gemini thought signatures from Fuelix provider-specific fields."""

    def _add_chat_completion_chunk_delta(
        self,
        delta: dict[str, Any] | None,
    ) -> tuple[list[types.Part], str]:
        """Normalize streamed delta payloads before delegating to the base handler."""
        return super()._add_chat_completion_chunk_delta(_normalize_chat_mapping(delta))

    def _add_chat_completion_message(
        self,
        message: dict[str, Any] | None,
    ) -> tuple[list[types.Part], str]:
        """Normalize full message payloads before delegating to the base handler."""
        return super()._add_chat_completion_message(_normalize_chat_mapping(message))

    def _upsert_tool_call(self, tool_call: dict[str, Any]):
        """Preserve thought-signature metadata while merging tool-call fragments."""
        normalized_tool_call = _normalize_tool_call_thought_signature(tool_call)
        return super()._upsert_tool_call(normalized_tool_call)


async def close_adk_model_clients(agent_or_model: Any) -> None:
    """Close cached HTTP clients created by the project ADK model adapter."""
    model = getattr(agent_or_model, "model", agent_or_model)
    client = getattr(model, "__dict__", {}).get("_completions_http_client")
    if client is not None and hasattr(client, "aclose"):
        try:
            await client.aclose()
        except RuntimeError as exc:
            if "Event loop is closed" not in str(exc):
                raise


def _normalize_response_tool_calls(response: dict[str, Any]) -> None:
    """Normalize response message/delta tool-call containers in place."""
    choices = response.get("choices")
    if not isinstance(choices, list):
        return
    for choice in choices:
        if not isinstance(choice, dict):
            continue
        if "message" in choice:
            choice["message"] = _normalize_chat_mapping(choice.get("message"))
        if "delta" in choice:
            choice["delta"] = _normalize_chat_mapping(choice.get("delta"))


def _normalize_chat_mapping(value: dict[str, Any] | None) -> dict[str, Any]:
    """Ensure chat payload mappings use an empty list for explicit null tool calls."""
    if not isinstance(value, dict):
        return {}
    if value.get("tool_calls") is None and "tool_calls" in value:
        normalized = dict(value)
        normalized["tool_calls"] = []
        return normalized
    return value


def _normalize_tool_call_thought_signature(tool_call: dict[str, Any]) -> dict[str, Any]:
    """Copy provider thought-signature data into ADK-compatible extra content."""
    signature = _extract_provider_thought_signature(tool_call)
    if not signature:
        return tool_call
    extra_content = tool_call.get("extra_content")
    if isinstance(extra_content, dict) and isinstance(extra_content.get("google"), dict):
        if extra_content["google"].get("thought_signature"):
            return tool_call

    normalized = dict(tool_call)
    google_fields = dict((normalized.get("extra_content") or {}).get("google") or {})
    google_fields["thought_signature"] = signature
    extra = dict(normalized.get("extra_content") or {})
    extra["google"] = google_fields
    normalized["extra_content"] = extra
    return normalized


def _extract_provider_thought_signature(tool_call: dict[str, Any]) -> Any:
    """Extract a Gemini thought signature from provider-specific tool-call fields."""
    provider_fields = tool_call.get("provider_specific_fields")
    if isinstance(provider_fields, dict) and provider_fields.get("thought_signature"):
        return provider_fields["thought_signature"]

    function = tool_call.get("function")
    function_provider_fields = None
    if isinstance(function, dict):
        function_provider_fields = function.get("provider_specific_fields")
    elif hasattr(function, "provider_specific_fields"):
        function_provider_fields = function.provider_specific_fields
    if isinstance(function_provider_fields, dict):
        return function_provider_fields.get("thought_signature")
    return None


def _normalize_payload_tool_call_ids(payload: dict[str, Any]) -> None:
    """Strip embedded thought signatures from outbound tool-call identifiers."""
    for message in payload.get("messages", []):
        if message.get("role") == "assistant":
            for tool_call in message.get("tool_calls") or []:
                _normalize_assistant_tool_call_id(tool_call)
        elif message.get("role") == "tool":
            base_id, _ = _split_thought_signature_id(message.get("tool_call_id"))
            if base_id:
                message["tool_call_id"] = base_id


def _normalize_assistant_tool_call_id(tool_call: dict[str, Any]) -> None:
    """Move any thought signature encoded in a tool-call ID into extra metadata."""
    tool_call.pop("provider_specific_fields", None)

    base_id, signature = _split_thought_signature_id(tool_call.get("id"))
    if not base_id:
        return
    tool_call["id"] = base_id
    if not signature:
        return

    extra = dict(tool_call.get("extra_content") or {})
    google_fields = dict(extra.get("google") or {})
    google_fields.setdefault("thought_signature", signature)
    extra["google"] = google_fields
    tool_call["extra_content"] = extra


def _split_thought_signature_id(value: Any) -> tuple[str | None, str | None]:
    """Split a tool-call ID into its base ID and appended thought signature."""
    if not isinstance(value, str) or _THOUGHT_SIGNATURE_SEPARATOR not in value:
        return value, None
    base_id, signature = value.split(_THOUGHT_SIGNATURE_SEPARATOR, 1)
    return base_id, signature


def _llm_trust_env() -> bool:
    """Return whether HTTP clients should honor proxy/TLS environment variables."""
    return os.getenv("LLM_TRUST_ENV", "false").strip().lower() in _TRUE_VALUES


class _LlmRateLimiter:
    """Per-event-loop throttle for the shared LLM proxy quota window."""

    def __init__(self) -> None:
        """Initialize concurrency and pacing controls from environment settings."""
        self._semaphore = asyncio.Semaphore(_read_int_env("LLM_MAX_CONCURRENCY", default=2, minimum=1))
        self._lock = asyncio.Lock()
        self._last_started_at = 0.0

    async def __aenter__(self) -> "_LlmRateLimiter":
        """Acquire a slot and enforce the minimum interval between request starts."""
        await self._semaphore.acquire()
        min_interval = _read_float_env("LLM_MIN_REQUEST_INTERVAL_SEC", default=1.5, minimum=0.0)
        if min_interval > 0:
            loop = asyncio.get_running_loop()
            async with self._lock:
                wait_sec = self._last_started_at + min_interval - loop.time()
                if wait_sec > 0:
                    await asyncio.sleep(wait_sec)
                self._last_started_at = loop.time()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        """Release the concurrency slot when the request completes."""
        self._semaphore.release()


def _llm_rate_limiter() -> _LlmRateLimiter:
    """Return the per-event-loop LLM rate limiter singleton."""
    loop = asyncio.get_running_loop()
    key = id(loop)
    limiter = _RATE_LIMITERS_BY_LOOP.get(key)
    if limiter is None:
        limiter = _LlmRateLimiter()
        _RATE_LIMITERS_BY_LOOP[key] = limiter
    return limiter


def _should_retry_http_error(exc: httpx.HTTPStatusError, *, attempt: int, max_attempts: int) -> bool:
    """Return whether an HTTP status error should be retried."""
    if attempt >= max_attempts:
        return False
    return exc.response.status_code in _RETRYABLE_HTTP_STATUS_CODES


async def _sleep_before_retry(
    exc: BaseException | None,
    *,
    attempt: int,
    max_attempts: int,
) -> None:
    """Sleep for the computed backoff delay before retrying an LLM request."""
    delay = _retry_delay_sec(exc, attempt=attempt)
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if status == 429:
        logger.warning(
            "LLM proxy quota limit hit; retrying in %.1fs (attempt %d/%d).",
            delay,
            attempt + 1,
            max_attempts,
        )
    await asyncio.sleep(delay)


def _retry_delay_sec(exc: BaseException | None, *, attempt: int) -> float:
    """Compute exponential-backoff retry delay, with special handling for 429s."""
    status = getattr(getattr(exc, "response", None), "status_code", None)
    retry_after = _retry_after_header_sec(exc)
    if status == 429:
        return retry_after or _read_float_env("LLM_429_RETRY_DELAY_SEC", default=65.0, minimum=1.0)

    initial_delay = _read_float_env("LLM_RETRY_INITIAL_DELAY_SEC", default=2.0, minimum=0.0)
    max_delay = _read_float_env("LLM_RETRY_MAX_DELAY_SEC", default=65.0, minimum=1.0)
    jitter = random.uniform(0.0, _read_float_env("LLM_RETRY_JITTER_SEC", default=1.0, minimum=0.0))
    return min(max_delay, initial_delay * (2 ** max(0, attempt - 1)) + jitter)


def _retry_after_header_sec(exc: BaseException | None) -> float | None:
    """Parse a numeric `Retry-After` header from an exception response if present."""
    headers = getattr(getattr(exc, "response", None), "headers", None)
    if not headers:
        return None
    raw = headers.get("retry-after")
    if not raw:
        return None
    try:
        return max(1.0, float(raw))
    except ValueError:
        return None


def _read_int_env(name: str, *, default: int, minimum: int) -> int:
    """Read an integer environment variable with fallback and minimum clamping."""
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        logger.warning("Invalid %s=%r; using %d.", name, raw, default)
        return default


def _read_float_env(name: str, *, default: float, minimum: float) -> float:
    """Read a float environment variable with fallback and minimum clamping."""
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return max(minimum, float(raw))
    except ValueError:
        logger.warning("Invalid %s=%r; using %.1f.", name, raw, default)
        return default
