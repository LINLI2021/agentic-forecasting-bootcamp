from pathlib import Path
import sys
import os

import gradio as gr
from dotenv import load_dotenv

_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

_no_proxy_hosts = {"127.0.0.1", "localhost", "::1"}
for _key in ("NO_PROXY", "no_proxy"):
    _current = os.environ.get(_key, "").strip()
    _entries = [entry.strip() for entry in _current.split(",") if entry.strip()]
    _merged = _entries + [host for host in _no_proxy_hosts if host not in _entries]
    os.environ[_key] = ",".join(_merged)

load_dotenv(_root / ".env")

from investigator import stream_agent_events

def _text_parts_from_adk_event(event) -> str:
    """Text parts only (skip tool call / tool response payloads)."""
    content = getattr(event, "content", None)
    if not content or not getattr(content, "parts", None):
        return ""
    pieces: list[str] = []
    for part in content.parts:
        if getattr(part, "function_call", None) or getattr(part, "function_response", None):
            continue
        t = getattr(part, "text", None)
        if t:
            pieces.append(t)
    return "".join(pieces)


def _parts_have_function_call(event) -> bool:
    """ identify if any of the parts in the event have a function call"""
    content = getattr(event, "content", None)
    if not content or not getattr(content, "parts", None):
        return False
    return any(getattr(p, "function_call", None) for p in content.parts)
  

async def submit_message(message, history):
    message = message.strip()
    if not message:
        yield "", history
        return

    history = list(history or [])
    history = history + [{"role": "user", "content": message}]
    yield "", history

    displayed = ""

    try:
        async for event in stream_agent_events(message):
            text = _text_parts_from_adk_event(event)
            if not text:
                continue

            updated = False

            if getattr(event, "partial", None) is True:
                if _parts_have_function_call(event):
                    continue
                displayed += text
                updated = True
            else:
                if _parts_have_function_call(event):
                    continue
                if displayed:
                    displayed += "\n" + text
                else:
                    displayed = text
                updated = True

            if updated:
                yield "", history + [{"role": "assistant", "content": displayed}]

        if not displayed:
            yield "", history + [{"role": "assistant", "content": "(No text in model response.)"}]

    except Exception as e:
        yield "", history + [{"role": "assistant", "content": f"**Error:** {e}"}]

with gr.Blocks(title="AML Investigation") as demo:
    gr.Markdown("<div style='text-align: center;'><h1>AML Investigation</h1></div>")
    
    chat = gr.Chatbot(height=500) 
    
    msg = gr.Textbox(
        show_label=False,
        lines=1,
        placeholder="Enter your question and press submit",
    )

    submit = gr.Button("Submit", variant="primary")

    submit.click(
        fn=submit_message,
        inputs=[msg, chat],
        outputs=[msg, chat],
        api_name="submit",
    )
    msg.submit(
        fn=submit_message,
        inputs=[msg, chat],
        outputs=[msg, chat],
    )

if __name__ == "__main__":
    demo.launch()
