import asyncio
from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from .content import ROOT
from .retrieval import refresh, status as index_status
from .gemini import gemini_answer
from .guidance import lift_status, mock_answer
from .schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)


async def update_index():
    while True:
        await asyncio.to_thread(refresh)
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(api):
    task = asyncio.create_task(update_index())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


def create_app(mode: str) -> FastAPI:
    if mode not in {"mock", "live"}:
        raise ValueError("METRO_MODE must be mock or live")
    api = FastAPI(title="Dubai Metro Access Assistant", lifespan=lifespan if mode == "live" else None)
    api.get("/api/index")(index_status)

    @api.get("/healthz")
    def health():
        return {"status": "ok", "mode": mode}

    @api.post("/api/chat", response_model=ChatResponse)
    def chat(request: ChatRequest):
        status = lift_status(request.question)
        if status:
            if mode == "mock":
                status.answer = "Mock response · " + status.answer
            return status
        if mode == "mock":
            return mock_answer(request.question)
        try:
            return gemini_answer(request.question)
        except Exception as error:
            logger.warning("Gemini request failed (%s)", type(error).__name__)
            raise HTTPException(status_code=502, detail="Gemini is unavailable. Browse the FAQ or try again later.") from error

    static = ROOT / "static"
    if static.is_dir():
        api.mount("/", StaticFiles(directory=static, html=True), name="frontend")
    return api


app = create_app(os.environ.get("METRO_MODE", "mock"))
