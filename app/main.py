import logging
import os

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from .content import ROOT
from .foundry import live_answer
from .gemini import gemini_answer
from .guidance import lift_status, mock_answer
from .schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)


def create_app(mode: str) -> FastAPI:
    if mode not in {"mock", "live"}:
        raise ValueError("METRO_MODE must be mock or live")
    api = FastAPI(title="Dubai Metro Access Assistant")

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
            answer = gemini_answer if request.provider == "gemini" else live_answer
            return answer(request.question)
        except Exception as error:
            logger.warning("%s request failed (%s)", request.provider, type(error).__name__)
            raise HTTPException(status_code=502, detail=f"{request.provider.title()} is unavailable. Try the other provider or browse the FAQ.") from error

    static = ROOT / "static"
    if static.is_dir():
        api.mount("/", StaticFiles(directory=static, html=True), name="frontend")
    return api


app = create_app(os.environ.get("METRO_MODE", "mock"))
