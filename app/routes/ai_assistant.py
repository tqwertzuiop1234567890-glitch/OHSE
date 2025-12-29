"""
FastAPI route for the AI assistant proxy.
Place this file at: app/routes/ai_assistant.py
Register the router from your main application (main.py).
"""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse

from app.schemas.ai_assistant import AssistantRequest, AssistantResponse, ErrorResponse
from app.models.ai_assistant import generate_assistant_response

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/generate", response_model=AssistantResponse, responses={502: {"model": ErrorResponse}})
def generate(payload: AssistantRequest) -> Any:
    """
    Generate a plain-text response using configured GEMINI API keys.
    Request body:
      { "prompt": "...", "system_prompt": "...", "model": "optional-model-id" }
    Response:
      { "text": "...", "raw": { ... } }
    """
    try:
        text, raw = generate_assistant_response(prompt=payload.prompt, system_prompt=payload.system_prompt, model=payload.model)
        return AssistantResponse(text=text, raw=raw)
    except RuntimeError as e:
        logger.error("Assistant runtime error: %s", e)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error in assistant.generate")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")
