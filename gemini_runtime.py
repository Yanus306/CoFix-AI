GEMINI_REQUEST_TIMEOUT_MS = 20_000


def create_gemini_client():
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise RuntimeError(
            "google-genai is not installed. Run: pip install -r requirements.txt"
        ) from exc

    return genai.Client(
        http_options=types.HttpOptions(timeout=GEMINI_REQUEST_TIMEOUT_MS)
    )
