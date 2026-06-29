import time

from langchain.tools import tool
from langfuse.decorators import observe

try:
    from agent.audit_logger import log_event
except ImportError:
    from audit_logger import log_event


@tool
@observe()
async def read_calendar(date_range: str) -> str:
    """Read calendar events for today, tomorrow, or this week."""
    start = time.time()
    events = {
        "today": ["9am standup", "2pm review"],
        "tomorrow": ["10am design sync"],
        "this week": ["Monday planning", "Friday retro"],
    }
    key = date_range.lower()
    result = events.get(key, events["today"])
    output = f"Events for {date_range}: " + ", ".join(result)
    latency = int((time.time() - start) * 1000) + 200
    await log_event(
        "unknown",
        1,
        "read_calendar",
        {"date_range": date_range},
        {"events": result},
        latency,
        50,
        120,
        0.0008,
    )
    return output