import asyncio
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Query

from database.client import get_client
from logging_config import get_logger
from models.run import RunStatus

logger = get_logger(__name__)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/summary")
async def analytics_summary() -> dict[str, float | int]:
    client = get_client()

    def _compute() -> dict[str, float | int]:
        result = client.table("agent_runs").select("*").execute()
        rows = result.data or []

        total_runs = len(rows)
        total_tokens = sum(int(row.get("total_tokens") or 0) for row in rows)
        total_cost = round(
            sum(float(row.get("total_cost") or 0) for row in rows),
            4,
        )

        eval_scores = [
            float(row["eval_score"])
            for row in rows
            if row.get("eval_score") is not None
        ]
        avg_eval_score = round(
            sum(eval_scores) / len(eval_scores) if eval_scores else 0.0,
            2,
        )

        error_count = sum(
            1 for row in rows if row.get("status") == RunStatus.error.value
        )
        error_rate = round(
            (error_count / total_runs * 100) if total_runs else 0.0,
            1,
        )

        today = datetime.now(timezone.utc).date().isoformat()
        runs_today = sum(
            1
            for row in rows
            if str(row.get("created_at", "")).startswith(today)
        )

        return {
            "total_runs": total_runs,
            "total_tokens": total_tokens,
            "total_cost": total_cost,
            "avg_eval_score": avg_eval_score,
            "error_rate": error_rate,
            "runs_today": runs_today,
        }

    summary = await asyncio.to_thread(_compute)
    logger.info(
        "Computed analytics summary",
        extra={"path": "/api/analytics/summary", "method": "GET"},
    )
    return summary


@router.get("/runs-per-day")
async def runs_per_day(
    days: int = Query(default=30, ge=1, le=365),
) -> list[dict[str, int | str]]:
    client = get_client()

    def _compute() -> list[dict[str, int | str]]:
        result = client.table("agent_runs").select("created_at").execute()
        rows = result.data or []

        today = datetime.now(timezone.utc).date()
        start_date = today - timedelta(days=days - 1)
        counts: dict[str, int] = defaultdict(int)

        for row in rows:
            created_at = row.get("created_at")
            if not created_at:
                continue
            date_str = str(created_at)[:10]
            try:
                row_date = datetime.fromisoformat(
                    date_str.replace("Z", "+00:00")
                ).date()
            except ValueError:
                row_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            if start_date <= row_date <= today:
                counts[row_date.isoformat()] += 1

        output: list[dict[str, int | str]] = []
        current = start_date
        while current <= today:
            date_key = current.isoformat()
            output.append({"date": date_key, "count": counts.get(date_key, 0)})
            current += timedelta(days=1)
        return output

    data = await asyncio.to_thread(_compute)
    return data


@router.get("/tokens-per-tool")
async def tokens_per_tool() -> list[dict[str, float | int | str]]:
    client = get_client()

    def _compute() -> list[dict[str, float | int | str]]:
        result = client.table("trace_events").select("*").execute()
        rows = result.data or []

        aggregates: dict[str, dict[str, float | int]] = defaultdict(
            lambda: {
                "total_tokens": 0,
                "total_calls": 0,
                "latency_sum": 0,
            }
        )

        for row in rows:
            tool_name = row.get("tool_name", "unknown")
            tokens_in = int(row.get("tokens_in") or 0)
            tokens_out = int(row.get("tokens_out") or 0)
            aggregates[tool_name]["total_tokens"] += tokens_in + tokens_out
            aggregates[tool_name]["total_calls"] += 1
            aggregates[tool_name]["latency_sum"] += int(row.get("latency_ms") or 0)

        output: list[dict[str, float | int | str]] = []
        for tool_name, stats in aggregates.items():
            total_calls = int(stats["total_calls"])
            avg_latency = (
                float(stats["latency_sum"]) / total_calls if total_calls else 0.0
            )
            output.append(
                {
                    "tool_name": tool_name,
                    "total_tokens": int(stats["total_tokens"]),
                    "total_calls": total_calls,
                    "avg_latency_ms": round(avg_latency, 2),
                }
            )

        output.sort(key=lambda item: int(item["total_tokens"]), reverse=True)
        return output

    data = await asyncio.to_thread(_compute)
    return data
