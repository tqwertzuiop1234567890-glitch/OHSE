"""
Pydantic schemas for AI assistant endpoints.
Place this file at: app/schemas/ai_assistant.py
"""

from pydantic import BaseModel, Field
from typing import Optional, Any, Dict


class AssistantRequest(BaseModel):
    prompt: str = Field(..., example="What are the top 3 hazards working in a warehouse?")
    system_prompt: Optional[str] = Field(None, example="You are an OHSE Safety Assistant.")
    model: Optional[str] = Field(None, description="Optional model id (e.g. 'gemini-1.5-mini')")


class AssistantResponse(BaseModel):
    text: str = Field(..., description="Plain text response produced by the AI")
    raw: Optional[Dict[str, Any]] = Field(None, description="Raw provider response for debugging")


class ErrorResponse(BaseModel):
    detail: str
