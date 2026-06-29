from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class RunStatus(str, Enum):
    running = "running"
    success = "success"
    error = "error"
    deleted = "deleted"


class RunCreate(BaseModel):
    session_id: str
    user_id: str
    prompt: str


class RunUpdate(BaseModel):
    final_response: Optional[str] = None
    status: Optional[RunStatus] = None
    eval_score: Optional[float] = Field(None, ge=0, le=10)
    total_tokens: Optional[int] = Field(None, ge=0)
    total_cost: Optional[float] = Field(None, ge=0)
    duration_ms: Optional[int] = Field(None, ge=0)


class RunResponse(BaseModel):
    id: str
    session_id: str
    user_id: str
    prompt: str
    final_response: Optional[str]
    status: RunStatus
    eval_score: Optional[float]
    total_tokens: int
    total_cost: float
    duration_ms: Optional[int]
    created_at: str
