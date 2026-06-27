"""Evaluator agent utilities for critique memo generation."""

from __future__ import annotations

import getpass
import uuid
from pathlib import Path

from aieng.agent_evals.async_client_manager import AsyncClientManager
from aieng.agent_evals.adk_model import build_adk_model, close_adk_model_clients
from aieng.agent_evals.langfuse import init_tracing
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.genai.types import AutomaticFunctionCallingConfig, GenerateContentConfig, HttpOptions, ThinkingConfig

from .models import CritiqueMemoModel

_DEFAULT_EVALUATOR_DESCRIPTION = "Analyzes AML evaluation failures and writes structured critique memos."
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CRITIQUE_MEMO_PROMPT_PATH = PROJECT_ROOT / "prompts" / "critique_memo_prompt.md"


def _make_gemini_compatible_schema(model_cls: type[CritiqueMemoModel]) -> dict:
    """Convert Pydantic JSON schema to a Gemini-compatible response schema payload."""
    schema = model_cls.model_json_schema()

    def _transform(node: object) -> object:
        if isinstance(node, dict):
            transformed: dict[str, object] = {}
            for key, value in node.items():
                if key == "additionalProperties":
                    continue
                transformed[key] = _transform(value)
            return transformed
        if isinstance(node, list):
            return [_transform(item) for item in node]
        return node

    return _transform(schema)

def _load_evaluator_prompt(path: Path = CRITIQUE_MEMO_PROMPT_PATH) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Evaluator prompt file not found: {path}")
    prompt = path.read_text(encoding="utf-8").strip()
    
    return prompt


def create_critique_memo_agent(
    name: str = "AmlEvaluationCritiqueMemoAgent",
    *,
    description: str | None = None,
    instructions: str | None = None,
    timeout_sec: int | None = None,
    enable_tracing: bool = True,
) -> LlmAgent:
    """Create the evaluator agent used for critique memo generation."""
    client_manager = AsyncClientManager.get_instance()
    base_prompt = _load_evaluator_prompt()

    if enable_tracing:
        init_tracing(service_name=name)

    return LlmAgent(
        name=name,
        description=description or _DEFAULT_EVALUATOR_DESCRIPTION,
        model=build_adk_model(client_manager.configs.default_evaluator_model, client_manager.configs),
        instruction=instructions or base_prompt,
        generate_content_config=GenerateContentConfig(
            http_options=HttpOptions(timeout=timeout_sec * 1000) if timeout_sec is not None else None,
            temperature=0.0,
            automatic_function_calling=AutomaticFunctionCallingConfig(maximum_remote_calls=20),
            thinking_config=ThinkingConfig(include_thoughts=False),
        ),
        output_schema=_make_gemini_compatible_schema(CritiqueMemoModel),
    )


async def generate_critique_memo_with_agent(
    *,
    prompt_text: str,
    timeout_sec: int | None = None,
) -> str:
    """Run critique memo agent and return final raw JSON text response."""
    agent = create_critique_memo_agent(timeout_sec=timeout_sec)
    runner = Runner(
        app_name="critique_memo_agent",
        agent=agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )

    final_text: str | None = None
    try:
        message = types.Content(parts=[types.Part(text=prompt_text)], role="user")
        async for event in runner.run_async(
            session_id=str(uuid.uuid4()),
            user_id=getpass.getuser(),
            new_message=message,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(part.text or "" for part in event.content.parts if part.text)
    finally:
        try:
            await runner.close()
        finally:
            await close_adk_model_clients(agent)

    if not final_text:
        raise RuntimeError("Critique memo agent returned no final response text.")
    return final_text.strip()
