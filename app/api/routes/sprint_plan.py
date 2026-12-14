import asyncio
import json
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.core.ai_provider import get_chat_model
from app.core.gemini_errors import handle_gemini_errors
from app.schemas.sprint_plan import SprintPlanRequest, SprintPlanResponse
from app.services.sprint_agent.agent import run_sprint_agent

router = APIRouter(prefix="/api/v1", tags=["sprint-agent"])
logger = logging.getLogger("uvicorn.error")
_run_agent = handle_gemini_errors(run_sprint_agent)


@router.post("/sprint-plan", response_model=SprintPlanResponse)
async def sprint_plan(payload: SprintPlanRequest) -> SprintPlanResponse:
    """Agentic sprint assignment: tool-calling loop over a read-only snapshot. Proposes only."""
    return await _run_agent(payload, get_chat_model("sprint_agent"))


@router.post("/sprint-plan/stream")
async def sprint_plan_stream(payload: SprintPlanRequest) -> StreamingResponse:
    """Same agent, streamed as NDJSON while it works.

    Events, one JSON object per line:
      {"type": "thinking", "step": n, "maxSteps": m}   model is choosing its next action
      {"type": "step", "data": TraceStep}              a tool call (or note) just finished
      {"type": "result", "data": SprintPlanResponse}   final plan (last line)
      {"type": "error", "status": code, "detail": msg} failure (last line)
    If the client disconnects, the agent task is cancelled so no further model calls are made.
    """
    queue: asyncio.Queue[dict | None] = asyncio.Queue()

    async def produce() -> None:
        try:
            result = await _run_agent(payload, get_chat_model("sprint_agent"), on_event=queue.put)
            await queue.put({"type": "result", "data": result.model_dump()})
        except HTTPException as error:
            await queue.put({"type": "error", "status": error.status_code, "detail": error.detail})
        except asyncio.CancelledError:
            raise
        except Exception:  # never leak internals into the stream
            logger.exception("Sprint agent stream failed")
            await queue.put({"type": "error", "status": 500, "detail": "Sprint agent failed"})
        finally:
            await queue.put(None)

    async def lines():
        task = asyncio.create_task(produce())
        try:
            while (event := await queue.get()) is not None:
                yield json.dumps(event, ensure_ascii=False) + "\n"
        finally:
            task.cancel()

    return StreamingResponse(lines(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
