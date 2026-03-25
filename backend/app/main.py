from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.models.schemas import ErrorEnvelope
from app.routes.analyze import router as analyze_router
from app.routes.decision import router as decision_router
from app.routes.event import router as event_router
from app.routes.health import router as health_router
from app.routes.history import router as history_router
from app.routes.stream import router as stream_router
from app.services.event_store import EventStore
from app.services.log_hub import LogHub
from app.services.orchestrator import DecisionOrchestrator

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Monitoring Platform",
    version="1.0.0",
    description="FastAPI + LangChain multi-agent monitoring backend.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.parsed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event() -> None:
    event_store = EventStore(max_size=5000)
    log_hub = LogHub()
    orchestrator = DecisionOrchestrator(settings=settings, event_store=event_store, log_hub=log_hub)
    app.state.event_store = event_store
    app.state.log_hub = log_hub
    app.state.orchestrator = orchestrator
    logger.info("Application startup completed.")


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on path %s", request.url.path)
    payload = ErrorEnvelope(error="Internal server error", details={"path": request.url.path})
    return JSONResponse(status_code=500, content=payload.model_dump(mode="json"))


app.include_router(health_router)
app.include_router(analyze_router)
app.include_router(event_router)
app.include_router(decision_router)
app.include_router(history_router)
app.include_router(stream_router)
