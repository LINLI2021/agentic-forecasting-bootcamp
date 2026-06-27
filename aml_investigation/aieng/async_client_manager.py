"""Async client lifecycle manager for Gradio applications.

Provides idempotent initialization and proper cleanup of async clients
like OpenAI to prevent event loop conflicts during Gradio's hot-reload process.
"""

import logging
import os

import httpx
from aieng.configs import Configs
from aieng.llm_proxy_config import backend_agent_llm_headers
from aieng.tls import build_httpx_client
from langfuse import Langfuse
from langfuse.openai import AsyncOpenAI


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def _build_openai_client_kwargs(configs: Configs) -> dict:
    """Build AsyncOpenAI kwargs using the configured LLM proxy."""
    api_key = configs.openai_api_key.get_secret_value()
    kwargs = {
        "api_key": api_key,
        "base_url": configs.openai_base_url,
        "default_headers": backend_agent_llm_headers(api_key),
        "http_client": httpx.AsyncClient(timeout=None, trust_env=_llm_trust_env()),
        "max_retries": 0,
    }
    return kwargs


def _llm_trust_env() -> bool:
    return os.getenv("LLM_TRUST_ENV", "false").strip().lower() == "true"


def _read_langfuse_timeout_sec(default: int = 120) -> int:
    """Read Langfuse request timeout from env with safe fallback."""
    raw = os.getenv("LANGFUSE_TIMEOUT_SEC") 
    if raw is None or raw.strip() == "":
        return default
    try:
        return max(1, int(float(raw)))
    except ValueError:
        logger.warning("Invalid LANGFUSE timeout value %r. Using default %ds.", raw, default)
        return default


class AsyncClientManager:
    """Manages async client lifecycle with lazy initialization and cleanup.

    This class ensures clients are created only once and properly closed,
    preventing ResourceWarning errors from unclosed event loops.

    Parameters
    ----------
    configs: Configs | None, optional, default=None
        Configuration object for client setup. If None, a new ``Configs()`` is created.

    Examples
    --------
    >>> manager = AsyncClientManager()
    >>> # Access clients (created on first access)
    >>> openai = manager.openai_client
    >>> langfuse = manager.langfuse_client
    >>> # In finally block or cleanup
    >>> await manager.close()
    """

    _singleton_instance: "AsyncClientManager | None" = None

    @classmethod
    def get_instance(cls) -> "AsyncClientManager":
        """Get the singleton instance of the client manager.

        Returns
        -------
        AsyncClientManager
            The singleton instance of the client manager.
        """
        if cls._singleton_instance is None:
            cls._singleton_instance = AsyncClientManager()
        return cls._singleton_instance

    def __init__(self, configs: Configs | None = None) -> None:
        """Initialize manager with optional configs.

        Parameters
        ----------
        configs : Configs | None, optional
            Configuration object for client setup. If None, a new ``Configs()``
            is created.
        """
        self._configs: Configs | None = configs
        self._openai_client: AsyncOpenAI | None = None
        self._langfuse_client: Langfuse | None = None
        self._langfuse_httpx_client: httpx.Client | None = None
        self._otel_instrumented: bool = False
        self._initialized: bool = False

    @property
    def configs(self) -> Configs:
        """Get or create configs instance.

        Returns
        -------
        Configs
            The configuration instance.
        """
        if self._configs is None:
            self._configs = Configs()  # type: ignore[call-arg]
        return self._configs

    @property
    def openai_client(self) -> AsyncOpenAI:
        """Get or create OpenAI client.

        Returns
        -------
        AsyncOpenAI
            The OpenAI async client instance.
        """
        if self._openai_client is None:
            self._openai_client = AsyncOpenAI(**_build_openai_client_kwargs(self.configs))
            self._initialized = True
        return self._openai_client

    @property
    def langfuse_client(self) -> Langfuse:
        """Get or create Langfuse client.

        Returns
        -------
        Langfuse
            The Langfuse client instance.
        """
        if self._langfuse_client is None:
            timeout_sec = _read_langfuse_timeout_sec(default=120)
            self._langfuse_httpx_client = build_httpx_client(timeout=timeout_sec)
            self._langfuse_client = Langfuse(
                public_key=self.configs.langfuse_public_key,
                secret_key=self.configs.langfuse_secret_key.get_secret_value()
                if self.configs.langfuse_secret_key
                else None,
                host=self.configs.langfuse_host,
                timeout=timeout_sec,
                httpx_client=self._langfuse_httpx_client,
            )
            logger.info("Langfuse client initialized with request timeout: %ds", timeout_sec)
            self._initialized = True
        return self._langfuse_client

    @property
    def otel_instrumented(self) -> bool:
        """Check if OpenTelemetry instrumentation has been set up.

        Returns
        -------
        bool
            True if OTEL instrumentation is active, False otherwise.
        """
        return self._otel_instrumented

    @otel_instrumented.setter
    def otel_instrumented(self, value: bool) -> None:
        """Set the OpenTelemetry instrumentation state.

        Parameters
        ----------
        value : bool
            The new instrumentation state.
        """
        self._otel_instrumented = value

    async def close(self) -> None:
        """Close all initialized async clients.

        This method closes the OpenAI client and Langfuse client
        if they have been initialized.
        """
        close_errors: list[tuple[str, Exception]] = []

        if self._openai_client is not None:
            try:
                await self._openai_client.close()
            except Exception as exc:  # pragma: no cover - defensive cleanup path
                close_errors.append(("openai", exc))
            finally:
                self._openai_client = None

        if self._langfuse_client is not None:
            try:
                self._langfuse_client.flush()
            except Exception as exc:  # pragma: no cover - defensive cleanup path
                close_errors.append(("langfuse", exc))
            finally:
                self._langfuse_client = None
        if self._langfuse_httpx_client is not None:
            try:
                self._langfuse_httpx_client.close()
            except Exception as exc:  # pragma: no cover - defensive cleanup path
                close_errors.append(("langfuse_httpx", exc))
            finally:
                self._langfuse_httpx_client = None

        self._initialized = False

        for client_name, exc in close_errors:
            message = str(exc)
            if "Event loop is closed" in message:
                logger.debug("Suppressed close warning for %s client: %s", client_name, message)
            else:
                logger.warning("Failed to close %s client cleanly: %s", client_name, message)

    def is_initialized(self) -> bool:
        """Check if any clients have been initialized.

        Returns
        -------
        bool
            True if any clients have been initialized, False otherwise.
        """
        return self._initialized
