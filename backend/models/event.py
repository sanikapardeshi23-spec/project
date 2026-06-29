from typing import Optional

from pydantic import BaseModel, Field


class TraceEventCreate(BaseModel):
    run_id: str
    step_number: int = Field(ge=1)
    tool_name: str
    input_payload: dict
    output_payload: Optional[dict] = None
    latency_ms: int = Field(ge=0)
    tokens_in: Optional[int] = Field(None, ge=0)
    tokens_out: Optional[int] = Field(None, ge=0)
    cost_usd: Optional[float] = Field(None, ge=0)
    error: Optional[str] = None


class TraceEventResponse(TraceEventCreate):
    id: str
    created_at: str
