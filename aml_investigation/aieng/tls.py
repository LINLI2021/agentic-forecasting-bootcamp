"""Helpers for building HTTPS clients with consistent TLS settings.

This module decides which certificates to trust for outbound HTTPS requests.
It looks for CA bundle paths in environment variables, can use the system
trust store when available, and falls back to default client behavior when no
custom setup is found.

It also provides small helpers to build configured ``httpx`` and ``requests``
clients, including optional support for honoring proxy and related environment
settings through ``LANGFUSE_TRUST_ENV``.
"""

from __future__ import annotations

import os
import ssl
from pathlib import Path

import httpx
import requests
from requests.adapters import HTTPAdapter

try:
    import truststore
except ImportError:
    truststore = None


_EXPLICIT_CA_ENV_KEYS = ("REQUESTS_CA_BUNDLE", "SSL_CERT_FILE")
_FALLBACK_CA_ENV_KEYS = ("CURL_CA_BUNDLE",)
_TRUE_VALUES = {"1", "true", "yes", "on"}


def _resolve_ca_bundle_path(*, include_fallback: bool) -> str | None:
    """Return the first configured CA bundle path that exists on disk."""
    env_keys = _EXPLICIT_CA_ENV_KEYS + (_FALLBACK_CA_ENV_KEYS if include_fallback else ())
    for env_key in env_keys:
        path = os.environ.get(env_key)
        if path and Path(path).exists():
            return path
    return None


def build_ssl_context() -> ssl.SSLContext | None:
    """Create an SSL context from env configuration or the system trust store."""
    ca_bundle_path = _resolve_ca_bundle_path(include_fallback=False)
    if ca_bundle_path:
        return ssl.create_default_context(cafile=ca_bundle_path)

    if truststore is not None:
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

    ca_bundle_path = _resolve_ca_bundle_path(include_fallback=True)
    if ca_bundle_path:
        return ssl.create_default_context(cafile=ca_bundle_path)

    return None


def build_httpx_client(*, timeout: int | None = None) -> httpx.Client:
    """Build an HTTPX client with the best available TLS verification settings."""
    verify = build_ssl_context() or True
    trust_env = os.getenv("LANGFUSE_TRUST_ENV", "false").strip().lower() in _TRUE_VALUES
    return httpx.Client(verify=verify, timeout=timeout, trust_env=trust_env)


class _SSLContextAdapter(HTTPAdapter):
    """Requests adapter that injects a custom SSL context into urllib3."""

    def __init__(self, ssl_context: ssl.SSLContext, **kwargs: object) -> None:
        self._ssl_context = ssl_context
        super().__init__(**kwargs)

    def init_poolmanager(self, *args: object, **kwargs: object) -> None:
        kwargs["ssl_context"] = self._ssl_context
        super().init_poolmanager(*args, **kwargs)

    def proxy_manager_for(self, *args: object, **kwargs: object):
        kwargs["ssl_context"] = self._ssl_context
        return super().proxy_manager_for(*args, **kwargs)


def build_requests_session() -> requests.Session:
    """Build a requests session that mirrors Langfuse TLS verification settings."""
    session = requests.Session()
    session.trust_env = os.getenv("LANGFUSE_TRUST_ENV", "false").strip().lower() in _TRUE_VALUES
    ssl_context = build_ssl_context()
    if ssl_context is not None:
        adapter = _SSLContextAdapter(ssl_context)
        session.mount("https://", adapter)
    else:
        ca_bundle_path = _resolve_ca_bundle_path(include_fallback=True)
        if ca_bundle_path:
            session.verify = ca_bundle_path

    return session
