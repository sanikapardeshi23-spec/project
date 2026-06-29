import asyncio
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request

from database.client import get_client
from logging_config import get_logger
from models.run import RunCreate, RunResponse, RunStatus, RunUpdate

logger = get_logger(__name__)

router = APIRouter(prefix="/api/runs", tags=["runs"])


def _row_to_run(row: dict) -> RunResponse:
    return RunResponse(
        id=row["id"],
        session_id=row["session_id"],
        user_id=row["user_id"],
        prompt=row["prompt"],
        final_response=row.get("final_response"),
        status=RunStatus(row["status"]),
        eval_score=row.get("eval_score"),
        total_tokens=row.get("total_tokens") or 0,
        total_cost=float(row.get("total_cost") or 0),
        duration_ms=row.get("duration_ms"),
        created_at=row["created_at"],
    )


@router.get("", response_model=list[RunResponse])
async def list_runs(
    limit: int = Query(default=100, ge=1, le=500),
    status: Optional[RunStatus] = None,
    user_id: Optional[str] = None,
) -> list[RunResponse]:
    client = get_client()

    def _fetch() -> list[dict]:
        query = (
            client.table("agent_runs")
            .select("*")
            .order("created_at", desc=True)
            .limit(limit)
        )
        if status is not None:
            query = query.eq("status", status.value)
        if user_id is not None:
            query = query.eq("user_id", user_id)
        return query.execute().data or []

    rows = await asyncio.to_thread(_fetch)
    logger.info(
        "Listed agent runs",
        extra={"path": "/api/runs", "method": "GET"},
    )
    return [_row_to_run(row) for row in rows]


@router.get("/{run_id}", response_model=RunResponse)
async def get_run(run_id: str) -> RunResponse:
    client = get_client()

    def _fetch() -> Optional[dict]:
        result = (
            client.table("agent_runs")
            .select("*")
            .eq("id", run_id)
            .limit(1)
            .execute()
        )
        rows = result.data or []
        return rows[0] if rows else None

    row = await asyncio.to_thread(_fetch)
    if row is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return _row_to_run(row)


@router.post("", response_model=RunResponse, status_code=201)
async def create_run(body: RunCreate) -> RunResponse:
    client = get_client()
    run_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    payload = {
        "id": run_id,
        "session_id": body.session_id,
        "user_id": body.user_id,
        "prompt": body.prompt,
        "status": RunStatus.running.value,
        "total_tokens": 0,
        "total_cost": 0.0,
        "created_at": created_at,
    }

    def _insert() -> dict:
        result = client.table("agent_runs").insert(payload).execute()
        return result.data[0]

    row = await asyncio.to_thread(_insert)
    logger.info(
        "Created agent run",
        extra={"path": "/api/runs", "method": "POST", "trace_id": run_id},
    )
    return _row_to_run(row)


@router.patch("/{run_id}", response_model=RunResponse)
async def update_run(run_id: str, body: RunUpdate) -> RunResponse:
    client = get_client()
    updates = body.model_dump(exclude_none=True, mode="json")
    if not updates:
        return await get_run(run_id)

    updates["updated_at"] = datetime.now(timezone.utc).isoformat()

    def _update() -> Optional[dict]:
        result = (
            client.table("agent_runs")
            .update(updates)
            .eq("id", run_id)
            .execute()
        )
        rows = result.data or []
        return rows[0] if rows else None

    row = await asyncio.to_thread(_update)
    if row is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return _row_to_run(row)


@router.delete("/{run_id}")
async def delete_run(run_id: str) -> dict[str, object]:
    client = get_client()
    now = datetime.now(timezone.utc).isoformat()

    def _soft_delete() -> bool:
        result = (
            client.table("agent_runs")
            .update({"status": RunStatus.deleted.value, "updated_at": now})
            .eq("id", run_id)
            .execute()
        )
        return bool(result.data)

    deleted = await asyncio.to_thread(_soft_delete)
    if not deleted:
        raise HTTPException(status_code=404, detail="Run not found")

    logger.info(
        "Soft deleted agent run",
        extra={"path": f"/api/runs/{run_id}", "method": "DELETE"},
    )
    return {"deleted": True, "id": run_id}
