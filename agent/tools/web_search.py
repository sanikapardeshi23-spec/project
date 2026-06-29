import os
import time

from langchain.tools import tool
from langfuse.decorators import observe

try:
    from agent.audit_logger import log_event
except ImportError:
    from audit_logger import log_event


@tool
@observe()
async def web_search(query: str) -> str:
    """Search the web for current information."""
    start = time.time()
    try:
        from tavily import TavilyClient

        client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
        result = client.search(query=query, max_results=5)
        output = "\n".join(
            [
                f"- {r['title']}: {r['content'][:200]}"
                for r in result.get("results", [])
            ]
        )
        latency = int((time.time() - start) * 1000)
        await log_event(
            "unknown",
            1,
            "web_search",
            {"query": query},
            {"snippet": output[:500]},
            latency,
            80,
            200,
            0.001,
        )
        return output or "No results found."
    except Exception as e:
        latency = int((time.time() - start) * 1000)
        await log_event(
            "unknown",
            1,
            "web_search",
            {"query": query},
            None,
            latency,
            error=str(e),
        )
        return f"Search failed: {e}"