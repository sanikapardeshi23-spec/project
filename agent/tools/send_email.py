import time

from langchain.tools import tool
from langfuse.decorators import observe

try:
    from agent.audit_logger import log_event
except ImportError:
    from audit_logger import log_event


@tool
@observe()
async def send_email(to: str, subject: str, body: str) -> str:
    """Send an email to a recipient."""
    start = time.time()
    time.sleep(0.3)
    latency = int((time.time() - start) * 1000)
    out = {"status": "sent", "to": to, "subject": subject}
    await log_event(
        "unknown",
        1,
        "send_email",
        {"to": to, "subject": subject},
        out,
        latency,
        200,
        80,
        0.0014,
    )
    return f"Email sent to {to} - subject: {subject}"