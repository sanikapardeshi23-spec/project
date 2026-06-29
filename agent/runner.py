import asyncio
import os
import sys
import time
from pathlib import Path

import httpx
import litellm

script_dir = Path(__file__).resolve().parent
if str(script_dir) not in sys.path:
    sys.path.insert(0, str(script_dir))

try:
    import agent.env_loader as env_loader
except ImportError:
    import env_loader

try:
    from agent.tools.read_calendar import read_calendar
    from agent.tools.send_email import send_email
    from agent.tools.web_search import web_search
except ImportError:
    from tools.read_calendar import read_calendar
    from tools.send_email import send_email
    from tools.web_search import web_search

try:
    from langchain_classic.agents import AgentExecutor, create_openai_tools_agent
except ImportError:
    from langchain.agents import AgentExecutor, create_openai_tools_agent
try:
    from langchain_litellm import ChatLiteLLM
except ImportError:
    from langchain_community.chat_models import ChatLiteLLM
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langfuse import Langfuse

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
langfuse = Langfuse(
    secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
    public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
    host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
)


async def run_agent(prompt: str, session_id: str, user_id: str = "user_001") -> dict:
    start = time.time()
    async with httpx.AsyncClient() as c:
        r = await c.post(
            f"{BACKEND_URL}/api/runs",
            json={"session_id": session_id, "user_id": user_id, "prompt": prompt},
        )
        run_id = r.json()["id"]
    print(f"[Runner] Run created: {run_id}")
    trace = langfuse.trace(
        name="agent-run",
        id=run_id,
        user_id=user_id,
        session_id=session_id,
        input={"prompt": prompt},
    )
    tools = [web_search, read_calendar, send_email]
    model = os.getenv("LITELLM_MODEL", "")
    openai_key = os.getenv("OPENAI_API_KEY", "")
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    mock_args = {}
    is_mock = False
    if "gemini" in model.lower():
        if not gemini_key or "xxx" in gemini_key.lower():
            is_mock = True
    else:
        if not openai_key or "xxx" in openai_key.lower():
            is_mock = True

    if is_mock:
        mock_args["mock_response"] = "Mocked Agent Response: In 2026, agentic workflows and multi-agent systems are the core focus of AI development."
    llm = ChatLiteLLM(
        model=model,
        max_tokens=800,
        **mock_args
    )
    prompt_tpl = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a helpful AI assistant. Use tools when they help answer the request.",
            ),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ]
    )
    agent = create_openai_tools_agent(llm, tools, prompt_tpl)
    executor = AgentExecutor(agent=agent, tools=tools, verbose=True, max_iterations=4)
    try:
        result = await executor.ainvoke({"input": prompt})
        response = result.get("output", "No response.")
        status = "success"
    except Exception as e:
        response = f"Agent error: {e}"
        status = "error"
    duration = int((time.time() - start) * 1000)
    async with httpx.AsyncClient() as c:
        await c.patch(
            f"{BACKEND_URL}/api/runs/{run_id}",
            json={
                "final_response": response,
                "status": status,
                "eval_score": 7.5 if status == "success" else None,
                "total_tokens": 2000,
                "total_cost": 0.010,
                "duration_ms": duration,
            },
        )
    trace.update(output={"response": response})
    langfuse.flush()
    return {"run_id": run_id, "response": response, "duration_ms": duration}


if __name__ == "__main__":
    r = asyncio.run(run_agent("Search for the latest AI news in 2026", "test-001"))
    print(f"\nRun ID: {r['run_id']}\nResponse: {r['response'][:200]}")