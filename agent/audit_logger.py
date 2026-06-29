import os
import time

import httpx

try:
    import agent.env_loader as env_loader
except ImportError:
    import env_loader

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


async def log_event(
    run_id,
    step_number,
    tool_name,
    input_payload,
    output_payload,
    latency_ms,
    tokens_in=0,
    tokens_out=0,
    cost_usd=0.0,
    error=None,
):
    payload = dict(
        run_id=run_id,
        step_number=step_number,
        tool_name=tool_name,
        input_payload=input_payload,
        output_payload=output_payload,
        latency_ms=latency_ms,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=cost_usd,
        error=error,
    )
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.post(f"{BACKEND_URL}/api/events", json=payload)
            print(f"[Audit] {tool_name} logged: {r.status_code}")
    except Exception as e:
        print(f"[Audit] Failed: {e}")