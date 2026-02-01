import time
import cohere
from app.config import COHERE_API_KEY
from app.logger import logger
from app.metrics import (
    cohere_success_total,
    cohere_failure_total,
    cohere_tokens_total,
    api_latency_seconds
)

client = cohere.Client(COHERE_API_KEY)


def _track_cohere_tokens(chat_response, operation: str):
    """Track token usage from Cohere response."""
    try:
        if hasattr(chat_response, 'meta') and chat_response.meta:
            billed = getattr(chat_response.meta, 'billed_units', None)
            if billed:
                input_tokens = getattr(billed, 'input_tokens', 0) or 0
                output_tokens = getattr(billed, 'output_tokens', 0) or 0
                cohere_tokens_total.labels(operation=operation, type="input").inc(input_tokens)
                cohere_tokens_total.labels(operation=operation, type="output").inc(output_tokens)
                logger.info(f"📊 Cohere [{operation}] tokens: input={input_tokens}, output={output_tokens}")
    except Exception as e:
        logger.warning(f"⚠️ Could not track Cohere tokens: {e}")


def extract_dataset_from_text(text: str, columns: list[str] = None) -> list[dict]:
    """
    Uses Cohere Command R+ to convert a free-form LLM snippet into structured JSON (table-like) data.
    Returns a list of dictionaries (rows).
    """
    logger.info(" Extracting structured data using Cohere Command R+")

    prompt = (
        "You're a data extraction agent.\n"
        "Given the following business insight or answer text, extract a clean dataset in JSON format.\n"
        "Return only valid JSON — a list of dictionaries (each one is a row). Do NOT include explanations or markdown.\n"
    )

    if columns:
        prompt += f"Ensure the following columns are included: {', '.join(columns)}.\n"

    prompt += f"\nInsight:\n{text.strip()}\n\nReturn the dataset only:"

    start_time = time.time()
    try:
        chat = client.chat(
            model="command-r-plus-08-2024",
            temperature=0.0,
            max_tokens=600,
            message=prompt,
        )

        latency = time.time() - start_time
        api_latency_seconds.labels(service="cohere").observe(latency)
        cohere_success_total.labels(operation="extract").inc()
        _track_cohere_tokens(chat, "extract")

        extracted = chat.text.strip()

        if extracted.startswith("```json"):
            extracted = extracted.split("```json")[-1].strip().rstrip("```").strip()

        logger.info(" Extraction successful")
        return eval(extracted) if extracted.startswith("[") else []

    except Exception as e:
        latency = time.time() - start_time
        api_latency_seconds.labels(service="cohere").observe(latency)
        cohere_failure_total.labels(operation="extract").inc()
        logger.error(f" Dataset extraction failed: {e}")
        return []
