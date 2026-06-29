import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from database.client import get_client
from logging_config import get_logger
from models.event import TraceEventCreate, TraceEventResponse

logger = get_logger(__name__)

router = APIRouter(prefix="/api", tags=["events"])


def _row_to_event(row: dict) -> TraceEventResponse:
    return TraceEventResponse(
        id=row["id"],
        run_id=row["run_id"],
        step_number=row["step_number"],
        tool_name=row["tool_name"],
        input_payload=row["input_payload"],
        output_payload=row.get("output_payload"),
        latency_ms=row["latency_ms"],
        tokens_in=row.get("tokens_in"),
        tokens_out=row.get("tokens_out"),
        cost_usd=row.get("cost_usd"),
        error=row.get("error"),
        created_at=row["created_at"],
    )


async def _run_exists(run_id: str) -> bool:
    client = get_client()

    def _fetch() -> bool:
        result = (
            client.table("agent_runs")
            .select("id")
            .eq("id", run_id)
            .limit(1)
            .execute()
        )
        return bool(result.data)

    return await asyncio.to_thread(_fetch)


@router.post("/events", response_model=TraceEventResponse, status_code=201)
async def create_event(
    body: TraceEventCreate,
    request: Request,
) -> TraceEventResponse:
    if not await _run_exists(body.run_id):
        raise HTTPException(status_code=404, detail="Run not found")

    client = get_client()
    event_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    payload = {
        "id": event_id,
        "run_id": body.run_id,
        "step_number": body.step_number,
        "tool_name": body.tool_name,
        "input_payload": body.input_payload,
        "output_payload": body.output_payload,
        "latency_ms": body.latency_ms,
        "tokens_in": body.tokens_in,
        "tokens_out": body.tokens_out,
        "cost_usd": body.cost_usd,
        "error": body.error,
        "created_at": created_at,
    }

    def _insert() -> dict:
        result = client.table("trace_events").insert(payload).execute()
        return result.data[0]

    row = await asyncio.to_thread(_insert)
    event = _row_to_event(row)

    queue = request.app.state.event_queue
    await queue.put(event.model_dump())

    logger.info(
        "Created trace event",
        extra={
            "path": "/api/events",
            "method": "POST",
            "trace_id": event_id,
        },
    )
    return event


@router.get("/runs/{run_id}/trace", response_model=list[TraceEventResponse])
async def get_run_trace(run_id: str) -> list[TraceEventResponse]:
    if not await _run_exists(run_id):
        raise HTTPException(status_code=404, detail="Run not found")

    client = get_client()

    def _fetch() -> list[dict]:
        result = (
            client.table("trace_events")
            .select("*")
            .eq("run_id", run_id)
            .order("step_number", desc=False)
            .execute()
        )
        return result.data or []

    rows = await asyncio.to_thread(_fetch)
    return [_row_to_event(row) for row in rows]


async def _sse_generator(queue: asyncio.Queue) -> AsyncGenerator[str, None]:
    while True:
        try:
            event = await asyncio.wait_for(queue.get(), timeout=15.0)
            yield f"data: {json.dumps(event)}\n\n"
        except asyncio.TimeoutError:
            yield ": ping\n\n"


@router.get("/events/stream")
async def stream_events(request: Request) -> StreamingResponse:
    queue: asyncio.Queue = request.app.state.event_queue
    generator = _sse_generator(queue)
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
