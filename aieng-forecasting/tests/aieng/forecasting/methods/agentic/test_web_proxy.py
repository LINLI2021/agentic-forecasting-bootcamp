"""Tests for agentic outbound web-proxy configuration."""

import os
import socket

import pytest
from aieng.forecasting.methods.agentic.web_proxy import apply_web_proxy_environment


_PROXY_KEYS = ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")


def _clear_proxy_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (*_PROXY_KEYS, "WEB_PROXY_URL", "WEB_PROXY_MODE"):
        monkeypatch.delenv(key, raising=False)


def test_web_proxy_url_maps_to_standard_proxy_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """Enabled WEB_PROXY_URL configures clients that honor standard variables."""
    _clear_proxy_environment(monkeypatch)
    monkeypatch.setenv("WEB_PROXY_URL", "http://corporate-proxy.example:8080")

    apply_web_proxy_environment()

    for key in _PROXY_KEYS:
        assert os.environ[key] == "http://corporate-proxy.example:8080"


def test_disabled_web_proxy_does_not_change_standard_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """WEB_PROXY_MODE=false leaves existing networking configuration alone."""
    _clear_proxy_environment(monkeypatch)
    monkeypatch.setenv("WEB_PROXY_URL", "http://corporate-proxy.example:8080")
    monkeypatch.setenv("WEB_PROXY_MODE", "false")

    apply_web_proxy_environment()

    assert all(key not in os.environ for key in _PROXY_KEYS)


def test_auto_mode_skips_unresolvable_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    """A non-boolean mode applies the proxy only when its hostname resolves."""
    _clear_proxy_environment(monkeypatch)
    monkeypatch.setenv("WEB_PROXY_URL", "http://missing-proxy.example:8080")
    monkeypatch.setenv("WEB_PROXY_MODE", "auto")

    def _raise_gaierror(*_args: object) -> None:
        raise socket.gaierror

    monkeypatch.setattr(socket, "getaddrinfo", _raise_gaierror)
    apply_web_proxy_environment()

    assert all(key not in os.environ for key in _PROXY_KEYS)


def test_force_false_preserves_existing_proxy_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """Non-forced application does not replace an existing proxy setting."""
    _clear_proxy_environment(monkeypatch)
    monkeypatch.setenv("WEB_PROXY_URL", "http://new-proxy.example:8080")
    monkeypatch.setenv("HTTPS_PROXY", "http://existing-proxy.example:8080")

    apply_web_proxy_environment(force=False)

    assert os.environ["HTTPS_PROXY"] == "http://existing-proxy.example:8080"
    assert os.environ["HTTP_PROXY"] == "http://new-proxy.example:8080"
