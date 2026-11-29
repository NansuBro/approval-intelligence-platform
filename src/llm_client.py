"""Minimal LLM client. Swap provider by changing LLM_API_URL, LLM_MODEL and the key in .env."""
import os
from pathlib import Path
import time

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

API_URL = os.getenv("LLM_API_URL", "https://api.mistral.ai/v1/chat/completions")
MODEL = os.getenv("LLM_MODEL", "mistral-small-latest")
API_KEY = os.getenv("LLM_API_KEY") or os.getenv("MISTRAL_API_KEY")


class LLMError(Exception):
    pass


def chat(messages, json_mode=False):
    if not API_KEY:
        raise LLMError("No API key found. Set LLM_API_KEY in .env")
    payload = {"model": MODEL, "messages": messages, "temperature": 0}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    last_status = None
    for attempt in range(3):
        try:
            r = httpx.post(API_URL, headers={"Authorization": f"Bearer {API_KEY}"},
                           json=payload, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):  # temporary: wait and retry
                last_status = r.status_code
                time.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except httpx.HTTPError as e:
            raise LLMError(f"LLM request failed: {e}") from e
    raise LLMError(f"LLM is busy (status {last_status}) after 3 attempts. Try again shortly.")