"""Shared Gemini model fallback policy for all CoFix AI features."""

import json
import os
from pathlib import Path


MODEL_FALLBACKS = (
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
)
MODEL_REQUEST_TIMEOUT_MS = 30000
MAX_CONSECUTIVE_TIMEOUTS = 2
MAX_TOTAL_MODEL_WAIT_SECONDS = 60
MODEL_STATE_ENV = "COFIX_MODEL_STATE_FILE"
DEFAULT_MODEL_STATE_FILE = ".cofix_model_state.json"


def model_candidates(primary_model=None, defaults=MODEL_FALLBACKS):
    """Return the requested model followed by unique fallback models."""
    primary = str(primary_model or defaults[0]).strip()
    candidates = []
    for model in (primary, *defaults):
        if model and model not in candidates:
            candidates.append(model)
    return candidates


def _state_path(path=None):
    return Path(path or os.environ.get(MODEL_STATE_ENV, DEFAULT_MODEL_STATE_FILE))


def load_current_model(path=None, defaults=MODEL_FALLBACKS):
    """Load the last model cursor, returning ``None`` for missing/invalid state."""
    state_path = _state_path(path)
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return None
    model = state.get("current_model") if isinstance(state, dict) else None
    return model if isinstance(model, str) and model in defaults else None


def save_current_model(model, path=None):
    """Persist the model to use when the next request starts."""
    state_path = _state_path(path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = state_path.with_suffix(state_path.suffix + ".tmp")
    temporary.write_text(
        json.dumps({"current_model": model}, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary.replace(state_path)


def rotating_model_candidates(primary_model=None, path=None, defaults=MODEL_FALLBACKS):
    """Return candidates starting at the persisted cursor and wrapping around."""
    candidates = model_candidates(primary_model, defaults)
    current = load_current_model(path, defaults)
    if current not in candidates:
        return candidates
    start = candidates.index(current)
    return candidates[start:] + candidates[:start]


def is_retryable_model_error(exc):
    """Identify temporary quota, availability, network, or output errors."""
    if isinstance(exc, (ConnectionError, TimeoutError, json.JSONDecodeError)):
        return True
    if exc.__class__.__name__ == "ModelResponseError":
        return True
    status_code = getattr(exc, "status_code", None)
    if status_code is None:
        status_code = getattr(exc, "code", None)
    if status_code in {404, 408, 429, 500, 502, 503, 504, 529}:
        return True
    text = str(exc).lower()
    return any(
        marker in text
        for marker in (
            "timeout",
            "unavailable",
            "high demand",
            "rate limit",
            "quota",
            "resource exhausted",
            "could not parse gemini response",
            "not found",
            "no longer available",
        )
    )


def is_timeout_error(exc):
    """Return whether an error consumed a model timeout window."""
    if isinstance(exc, TimeoutError):
        return True
    status_code = getattr(exc, "status_code", None)
    if status_code is None:
        status_code = getattr(exc, "code", None)
    if status_code in {408, 504}:
        return True
    text = str(exc).lower()
    return "timeout" in text or "timed out" in text
