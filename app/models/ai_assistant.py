"""
Server-side AI helper that calls Google's Generative Language API using API keys.
Place this file at: app/models/ai_assistant.py
"""
import os
import json
import threading
import time
from typing import Tuple, Dict, Any, List, Optional
import requests
import logging  # For better error logging

logger = logging.getLogger(__name__)

# Configuration from environment
# Updated to Gemini 2.5 Flash as requested; override via GEMINI_MODEL env for newer like gemini-3-flash-preview
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_TIMEOUT = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "20"))
MAX_ATTEMPTS_PER_KEY = int(os.getenv("MAX_ATTEMPTS_PER_KEY", "3"))

def _collect_keys() -> List[str]:
    """
    Collects keys from individual environment variables GEMINI_KEY_1 through GEMINI_KEY_4.
    """
    keys = []
    
    # Check for GEMINI_KEY_1, GEMINI_KEY_2, GEMINI_KEY_3, GEMINI_KEY_4
    for i in range(1, 5):
        key_name = f"GEMINI_KEY_{i}"
        val = os.getenv(key_name)
        if val and val.strip():
            keys.append(val.strip())
            
    # Fallback for standard naming
    if not keys:
        standard_key = os.getenv("GEMINI_API_KEY")
        if standard_key:
            keys.append(standard_key.strip())
    
    # Deduplicate while preserving order
    seen = set()
    unique_keys = []
    for k in keys:
        if k not in seen:
            seen.add(k)
            unique_keys.append(k)
    return unique_keys

_KEYS = _collect_keys()
_index_lock = threading.Lock()
_current_index = 0

def _get_and_advance_index() -> int:
    global _current_index
    with _index_lock:
        if not _KEYS:
            return -1
        idx = _current_index
        _current_index = (_current_index + 1) % len(_KEYS)
        return idx

def _make_request_with_key(key: str, model: str, prompt: str, system_prompt: Optional[str]) -> Dict[str, Any]:
    """
    Call the generativelanguage endpoint with strict plain text configuration.
    """
    model_name = model if model.startswith("models/") else f"models/{model}"
    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={key}"
    headers = {"Content-Type": "application/json"}
    
    # Ensure system prompt demands plain text and matches dashboard OHSE focus
    final_system_prompt = system_prompt or "You are a professional OHSE Safety Assistant. Help with workplace safety questions based on OSHA and international standards. Output ONLY plain text. No Markdown, bolding, or lists."
    
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}]
            }
        ],
        "system_instruction": {
            "role": "system",  # Required per API docs
            "parts": [{"text": final_system_prompt}]
        },
        "generationConfig": {
            "temperature": 0.2,
            "candidateCount": 1
            # Removed responseMimeType: Not supported in current docs; model handles plain text
        },
        "safetySettings": [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
            # Note: BLOCK_NONE allows more content but monitor for production; consider BLOCK_MEDIUM_AND_ABOVE for safety
        ]
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=GEMINI_TIMEOUT)
    resp.raise_for_status()
    return resp.json()

def _extract_text_from_response(raw: Dict[str, Any]) -> str:
    """
    Extracts the generated text from the JSON response object.
    """
    try:
        candidates = raw.get("candidates", [])
        if candidates:
            candidate = candidates[0]
            if candidate.get("finishReason") == "SAFETY":
                return "[Response blocked by safety filters]"
                
            content = candidate.get("content", {})
            parts = content.get("parts", [])
            if parts:
                return parts[0].get("text", "").strip()
    except Exception as e:
        logger.exception("Extraction error: %s", e)
    for k in ("text", "output_text", "message", "result"):
        v = raw.get(k)
        if isinstance(v, str):
            return v.strip()
    return json.dumps(raw)

def generate_assistant_response(prompt: str, system_prompt: Optional[str] = None, model: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
    """
    Primary entry point: rotates through API keys until success or exhaustion.
    """
    global _KEYS  # FIXED: Moved to the VERY TOP, before any reference to _KEYS
    
    if not _KEYS:
        _KEYS = _collect_keys()
        if not _KEYS:
            raise RuntimeError("No Gemini API keys found. Ensure GEMINI_KEY_1..4 are set in Render.")
    chosen_model = model or GEMINI_MODEL
    start_idx = _get_and_advance_index()
    num_keys = len(_KEYS)
    last_exc = None
    for i in range(num_keys):
        key_index = (start_idx + i) % num_keys
        key = _KEYS[key_index]
        
        for attempt in range(MAX_ATTEMPTS_PER_KEY):
            try:
                raw = _make_request_with_key(key=key, model=chosen_model, prompt=prompt, system_prompt=system_prompt)
                text = _extract_text_from_response(raw)
                return text, raw
            except requests.HTTPError as http_err:
                status = getattr(http_err.response, "status_code", None)
                logger.exception("HTTP error with key %s: %s", key, http_err)
                if status in [401, 403, 429]:
                    last_exc = http_err
                    break
                last_exc = http_err
            except requests.RequestException as req_err:
                logger.exception("Request error with key %s: %s", key, req_err)
                last_exc = req_err
            
            time.sleep((2 ** attempt) * 0.5)
    raise RuntimeError(f"All {num_keys} keys failed. Last error: {repr(last_exc)}")
