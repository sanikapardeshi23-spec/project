from pathlib import Path

from dotenv import load_dotenv

env_path = Path(r"C:\Users\DELL\Desktop\ai project\ai-agent-platform\backend\.env")
load_dotenv(dotenv_path=env_path, override=True)

import asyncio
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from database.client import test_connection
from logging_config import get_logger
from routers import analytics, events, runs, traces

logger = get_logger(__name__)

APP_VERSION = "1.0.0"


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        trace_id = str(uuid.uuid4())
        request.state.trace_id = trace_id
        start = time.perf_counter()

        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        logger.info(
            "HTTP request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "trace_id": trace_id,
            },
        )
        response.headers["X-Trace-Id"] = trace_id
        return response


class TraceIdResponseMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        response = await call_next(request)
        trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))
        content_type = response.headers.get("content-type", "")

        if "application/json" not in content_type:
            return response

        body = b""
        async for chunk in response.body_iterator:
            body += chunk

        try:
            payload = json.loads(body.decode())
        except (json.JSONDecodeError, UnicodeDecodeError):
            return Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )

        if isinstance(payload, dict):
            payload["trace_id"] = trace_id
        elif isinstance(payload, list):
            payload = {"data": payload, "trace_id": trace_id}

        headers = dict(response.headers)
        headers.pop("content-length", None)
        return JSONResponse(
            content=payload,
            status_code=response.status_code,
            headers=headers,
        )


app = FastAPI(title="AI Agent Platform API")

app.add_middleware(TraceIdResponseMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(runs.router)
app.include_router(traces.router)
app.include_router(events.router)
app.include_router(analytics.router)


@app.on_event("startup")
async def on_startup() -> None:
    app.state.event_queue = asyncio.Queue()
    database_connected = await test_connection()
    if database_connected:
        logger.info("Database connected successfully")
    else:
        logger.warning("Database connection failed")
    logger.info("AI Agent Platform API started")


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))
    logger.info(
        f"Unhandled exception: {exc}",
        extra={
            "path": request.url.path,
            "method": request.method,
            "trace_id": trace_id,
            "status_code": 500,
        },
    )
    return JSONResponse(
        status_code=500,
        content={"error": str(exc), "trace_id": trace_id},
    )


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": APP_VERSION,
    }
