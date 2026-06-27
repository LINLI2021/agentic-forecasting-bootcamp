"""Bridge project .env LLM proxy settings into the client stacks."""

from __future__ import annotations

import os
import socket
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv


_FALSE_VALUES = {"0", "false", "no", "off"}
_TRUE_VALUES = {"1", "true", "yes", "on"}
_PROXY_ENV_KEYS = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")
_API_KEY_ALIAS_ENV_KEYS = ("OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY")
_BASE_URL_ALIAS_ENV_KEYS = ("OPENAI_BASE_URL", "APIGEE_PROXY_URL")


def apply_project_llm_environment(*, force: bool = True) -> None:
    """Load root ``.env`` and map LLM proxy vars to provider aliases."""
    load_dotenv(_project_root() / ".env", override=force)

    web_proxy_url = os.getenv("WEB_PROXY_URL", "").strip()
    llm_proxy_url = os.getenv("LLM_PROXY_URL", "").strip()
    llm_api_key = os.getenv("LLM_API_KEY", "").strip()

    if web_proxy_url and _should_apply_web_proxy(web_proxy_url):
        for env_key in _PROXY_ENV_KEYS:
            _set_env(env_key, web_proxy_url, force=force)

    if llm_proxy_url:
        for env_key in _BASE_URL_ALIAS_ENV_KEYS:
            _set_env(env_key, llm_proxy_url, force=force)

    if llm_api_key:
        for env_key in _API_KEY_ALIAS_ENV_KEYS:
            _set_env(env_key, llm_api_key, force=force)


def backend_agent_llm_headers(api_key: str) -> dict[str, str]:
    """Return the bearer header shape used by the LLM proxy."""
    return {"Authorization": f"Bearer {api_key}"}


def _set_env(key: str, value: str, *, force: bool) -> None:
    if force or not os.environ.get(key):
        os.environ[key] = value


def _should_apply_web_proxy(proxy_url: str) -> bool:
    mode = os.getenv("WEB_PROXY_MODE", "true").strip().lower()
    if mode in _FALSE_VALUES or mode == "false":
        return False
    if mode in _TRUE_VALUES or mode == "true":
        return True

    host = urlparse(proxy_url).hostname
    if not host:
        return False
    try:
        socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    return True


def _project_root() -> Path:
    return Path(__file__).resolve().parents[3]
