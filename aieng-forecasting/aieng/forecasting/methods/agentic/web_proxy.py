"""Configure the outbound web proxy used by agentic HTTP clients."""

from __future__ import annotations

import os
import socket
from urllib.parse import urlparse


_FALSE_VALUES = {"0", "false", "no", "off"}
_TRUE_VALUES = {"1", "true", "yes", "on"}
_PROXY_ENV_KEYS = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")


def apply_web_proxy_environment(*, force: bool = True) -> None:
    """Map ``WEB_PROXY_URL`` to standard HTTP proxy environment variables.

    ``WEB_PROXY_MODE`` controls whether the mapping is applied. Truthy values
    enable it, falsy values disable it, and any other value (for example,
    ``auto``) enables it only when the proxy hostname resolves. The default is
    enabled, matching the AML investigation project's networking convention.

    The caller remains responsible for loading any ``.env`` file before this
    function runs. Agent construction calls this function automatically.

    Parameters
    ----------
    force : bool, default=True
        Replace existing standard proxy variables when ``True``. When
        ``False``, preserve each variable that already has a non-empty value.
    """
    web_proxy_url = os.getenv("WEB_PROXY_URL", "").strip()
    if not web_proxy_url or not _should_apply_web_proxy(web_proxy_url):
        return

    for env_key in _PROXY_ENV_KEYS:
        if force or not os.environ.get(env_key):
            os.environ[env_key] = web_proxy_url


def _should_apply_web_proxy(proxy_url: str) -> bool:
    mode = os.getenv("WEB_PROXY_MODE", "true").strip().lower()
    if mode in _FALSE_VALUES:
        return False
    if mode in _TRUE_VALUES:
        return True

    host = urlparse(proxy_url).hostname
    if not host:
        return False
    try:
        socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    return True
