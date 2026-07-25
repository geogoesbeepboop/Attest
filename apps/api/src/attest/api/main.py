from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from attest import __version__
from attest.config import settings
from attest.events.envelope import SCHEMA_VERSION, Envelope, heartbeat
from attest.events.outbox import stream_envelopes

app = FastAPI(
    title="Attest API",
    version=__version__,
    description="Auditability-first agentic close & variance platform.",
)

if settings.environment != "dev" and settings.receipt_key == "dev-only-receipt-key":
    # Fail closed at import time: a deployment without a real receipt key would
    # produce forgeable receipts, which is worse than not booting.
    raise RuntimeError("ATTEST_RECEIPT_KEY must be set outside dev")


class Health(BaseModel):
    status: str
    version: str
    event_schema_version: str


class CloseStatus(BaseModel):
    """Walking-skeleton stub of the Close Board summary — exists so the
    OpenAPI→TS codegen seam has a real typed route to prove the drift gate.
    Phase 1 replaces the stub values with fact-store-backed state."""

    period: str
    ingestion: str
    reconciliations_open: int
    exceptions_open: int
    signed_off: bool


@app.get("/healthz", response_model=Health)
def healthz() -> Health:
    return Health(status="ok", version=__version__, event_schema_version=SCHEMA_VERSION)


@app.get("/v1/close/status", response_model=CloseStatus)
def close_status() -> CloseStatus:
    return CloseStatus(
        period="FY2026-P00",
        ingestion="empty",
        reconciliations_open=0,
        exceptions_open=0,
        signed_off=False,
    )


@app.get("/v1/events/schema", response_model=Envelope)
def events_schema() -> Envelope:
    """The SSE feed's envelope, surfaced in OpenAPI so the generated TS client
    carries the event schema — the frontend reducer types against this."""
    return heartbeat()


@app.get("/v1/events/stream")
async def events_stream(request: Request) -> EventSourceResponse:
    # Last-Event-ID makes reconnects lossless: the browser sends the last SSE
    # id it saw and the cursor resumes after it.
    last_id = request.headers.get("last-event-id")
    start_after = int(last_id) if last_id and last_id.isdigit() else None

    async def gen() -> AsyncIterator[dict[str, str]]:
        async for item in stream_envelopes(start_after):
            out = {"event": item.envelope.type, "data": item.envelope.model_dump_json()}
            if item.id is not None:
                out["id"] = str(item.id)
            yield out

    return EventSourceResponse(gen())
