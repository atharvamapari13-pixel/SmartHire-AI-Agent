import json
import os
import re
from typing import Any
from urllib.parse import urlparse, urlunparse

import requests

DEFAULT_OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
DEFAULT_OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")


class LLMConnectionError(RuntimeError):
    """Raised when the local Ollama LLM server cannot be reached or returns an invalid response."""


class LLMResponseFormatError(ValueError):
    """Raised when the LLM output cannot be parsed into the expected structured JSON format."""


def ask_llm(
    prompt: str,
    model: str = DEFAULT_OLLAMA_MODEL,
    url: str = DEFAULT_OLLAMA_URL,
    timeout: int = 120,
    json_mode: bool = False,
) -> str:
    """Send a prompt to the Ollama generate endpoint and return the response text."""
    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }
    if json_mode:
        payload["format"] = "json"

    try:
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        llm_response = data.get("response")
        if not llm_response:
            return ""
        return str(llm_response).strip()
    except (requests.RequestException, ValueError) as exc:
        raise LLMConnectionError(
            "================================================================\n"
            "          LLM CONNECTION ERROR\n"
            "================================================================\n"
            f"Error details: {exc}\n\n"
            f"Ollama or '{model}' is not running properly.\n"
            "Please check the following points carefully:\n"
            "1. Ollama is installed properly\n"
            f"2. '{model}' model is downloaded (e.g., `ollama pull {model}`)\n"
            "3. Ollama server is running (`ollama serve`)\n"
            "4. Port 11434 is available (or OLLAMA_URL is configured)\n"
        ) from exc


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a JSON object from raw LLM output, tolerating markdown fences or surrounding prose."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        raise LLMResponseFormatError("LLM returned an empty response instead of JSON.")

    fence_match = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise LLMResponseFormatError(f"Invalid JSON returned by LLM: {exc}") from exc

    raise LLMResponseFormatError("LLM response did not contain a valid JSON object.")


def ask_llm_json(
    prompt: str,
    model: str = DEFAULT_OLLAMA_MODEL,
    url: str = DEFAULT_OLLAMA_URL,
    timeout: int = 120,
) -> dict[str, Any]:
    """Send a prompt requesting structured JSON output and return the parsed dictionary."""
    raw = ask_llm(prompt, model=model, url=url, timeout=timeout, json_mode=True)
    return extract_json_object(raw)


def check_ollama_health(url: str = DEFAULT_OLLAMA_URL, timeout: float = 2.0) -> tuple[bool, str]:
    """Check whether the Ollama server is reachable via its /api/tags endpoint."""
    parsed = urlparse(url)
    tags_url = urlunparse((parsed.scheme, parsed.netloc, "/api/tags", "", "", ""))
    try:
        resp = requests.get(tags_url, timeout=timeout)
        resp.raise_for_status()
        return True, "Connected"
    except requests.RequestException as exc:
        return False, str(exc)
