"""Single-provider structured generation. Never fail over to another cloud."""
import os
import logging
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from openai import OpenAI
from demo_mode import enabled as demo_enabled

load_dotenv(Path(__file__).with_name(".env"), override=False, interpolate=False)

MODELS = {"gemini": "gemini-3.5-flash-lite", "openai": "gpt-6.3-astra"}


def provider():
    if demo_enabled():
        return "local"
    name = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    return name if name in MODELS else "local"


def key(name):
    return os.getenv(f"{name.upper()}_API_KEY", "").strip()


def fallback():
    name = provider()
    if name == "local":
        return "disabled"
    return None if key(name) else "missing_key"


def generate(*, instructions, payload, schema, tokens):
    name = provider()
    if fallback():
        raise ValueError("Provider unavailable")
    model = os.getenv(f"{name.upper()}_MODEL", "").strip() or MODELS[name]
    try:
        if name == "gemini":
            options = genai.types.HttpOptions(timeout=25000, retry_options={"attempts": 1})
            with genai.Client(api_key=key(name), vertexai=False, http_options=options) as client:
                result = client.models.generate_content(
                    model=model, contents=payload,
                    config=genai.types.GenerateContentConfig(
                        system_instruction=instructions, max_output_tokens=tokens,
                        response_mime_type="application/json",
                        response_json_schema=schema.model_json_schema()))
            if not result.candidates or result.candidates[0].finish_reason != "STOP":
                raise ValueError("Incomplete generation")
            return schema.model_validate_json(result.text, strict=True)
        with OpenAI(api_key=key(name), timeout=25, max_retries=0) as client:
            result = client.responses.parse(
                model=model, store=False, instructions=instructions, input=payload,
                text_format=schema, max_output_tokens=tokens)
        if result.status != "completed" or not result.output_parsed:
            raise ValueError("Incomplete generation")
        return result.output_parsed
    except Exception as exc:
        logging.getLogger(__name__).warning("Generation failed (%s, %s, HTTP %s)",
                                            name, type(exc).__name__, getattr(exc, "code", None))
        # SDK and transport errors can contain request data. Keep them off the wire.
        raise ValueError("AI service unavailable") from exc
