from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DecisionStatus(str, Enum):
    ALERT = "ALERT"
    NORMAL = "NORMAL"


class EventInput(BaseModel):
    source: str = Field(default="frontend")
    event_type: str = Field(default="generic_event")
    payload: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    context: Dict[str, Any] = Field(default_factory=dict)


class DecisionRequest(BaseModel):
    interpreted_data: Dict[str, Any] = Field(default_factory=dict)
    risk_score: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    reason: str = Field(default="")


class AgentTrace(BaseModel):
    agent: str
    input: Dict[str, Any]
    output: Dict[str, Any]


class StructuredDecision(BaseModel):
    status: DecisionStatus
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str


class DecisionResponse(BaseModel):
    decision: StructuredDecision
    message: str
    event_id: str
    traces: List[AgentTrace] = Field(default_factory=list)
    processed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ApiEnvelope(BaseModel):
    ok: bool = True
    data: DecisionResponse


class ErrorEnvelope(BaseModel):
    ok: bool = False
    error: str
    details: Optional[Dict[str, Any]] = None


class StoredEvent(BaseModel):
    event_id: str
    event: EventInput
    decision: StructuredDecision
    message: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StreamLog(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    level: str = "INFO"
    message: str
    context: Dict[str, Any] = Field(default_factory=dict)
