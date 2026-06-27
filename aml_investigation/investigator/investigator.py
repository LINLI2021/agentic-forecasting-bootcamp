import asyncio
import uuid
from pathlib import Path

from aieng.agent_evals.async_client_manager import AsyncClientManager
from aieng.agent_evals.adk_model import build_adk_model, close_adk_model_clients
from aieng.agent_evals.aml_investigation.data import AnalystOutput
from aieng.agent_evals.db_manager import DbManager
from aieng.agent_evals.langfuse import init_tracing
from google.adk.agents import LlmAgent
from google.adk.agents.base_agent import AfterAgentCallback, BeforeAgentCallback
from google.adk.agents.llm_agent import AfterModelCallback, BeforeModelCallback
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.function_tool import FunctionTool
from google.genai import types
from google.genai.types import AutomaticFunctionCallingConfig, GenerateContentConfig, ThinkingConfig
from .tools import build_case_file_for_account



_DEFAULT_AGENT_DESCRIPTION = "AML Investigation Agent"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
ANALYST_PROMPT_PATH = PROJECT_ROOT / "prompts" / "investigator_prompt.md"
ORIGINAL_ANALYST_PROMPT_PATH = PROJECT_ROOT / "prompts" / "investigator_prompt_original.md"


def _load_analyst_prompt(path: Path = ANALYST_PROMPT_PATH) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Investigator prompt file not found: {path}")
    prompt = path.read_text(encoding="utf-8").strip()
    
    return prompt


def create_aml_investigation_agent(
    name: str = "AmlInvestigationAnalyst",
    *,
    description: str | None = None,
    instructions: str | None = None,
    prompt_path: Path = ANALYST_PROMPT_PATH,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: float | None = None,
    max_output_tokens: int | None = None,
    presence_penalty: float | None = None,
    frequency_penalty: float | None = None,
    seed: int | None = None,
    before_agent_callback: BeforeAgentCallback | None = None,
    after_agent_callback: AfterAgentCallback | None = None,
    before_model_callback: BeforeModelCallback | None = None,
    after_model_callback: AfterModelCallback | None = None,
    timeout_sec: int | None = None,
    enable_tracing: bool = True,
) -> LlmAgent:
    """Create a configured AML investigation agent."""
    client_manager = AsyncClientManager.get_instance()
    base_prompt = _load_analyst_prompt(prompt_path)

    db = DbManager().aml_db(agent_name=name)

    if enable_tracing:
        init_tracing(service_name=name)

    return LlmAgent(
        name=name,
        description=description or _DEFAULT_AGENT_DESCRIPTION,
        before_agent_callback=before_agent_callback,
        after_agent_callback=after_agent_callback,
        model=build_adk_model(client_manager.configs.default_planner_model, client_manager.configs),
        instruction=instructions or base_prompt,
        tools=[FunctionTool(db.get_schema_info), FunctionTool(db.execute), FunctionTool(build_case_file_for_account)],
        generate_content_config=GenerateContentConfig(
            temperature=temperature if temperature is not None else 0.0,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            seed=seed,
            automatic_function_calling=AutomaticFunctionCallingConfig(maximum_remote_calls=20),
            thinking_config=ThinkingConfig(include_thoughts=True),
        ),
        output_schema=AnalystOutput,
        before_model_callback=before_model_callback,
        after_model_callback=after_model_callback,
    )


async def stream_agent_events(user_text: str):
    """Yield ADK events from the AML investigator agent."""
    loop = asyncio.get_event_loop()
    agent = await loop.run_in_executor(None, create_aml_investigation_agent)

    runner = Runner(
        app_name="aml_investigator_agent",
        agent=agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )
    try:
        message = types.Content(parts=[types.Part(text=user_text.strip())], role="user")
        async for event in runner.run_async(
            session_id=str(uuid.uuid4()),
            user_id="YourUserID",  # Replace with your preferred user ID
            new_message=message,
            run_config=RunConfig(streaming_mode=StreamingMode.SSE),
        ):
            yield event
    finally:
        try:
            await runner.close()
        finally:
            await close_adk_model_clients(agent)
