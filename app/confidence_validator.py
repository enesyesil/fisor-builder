import time
import cohere
import json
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


def evaluate_confidence(insight_text: str) -> dict:
    """
    Evaluates the factual reliability of a structured insight using Cohere R+.
    Returns:
    - confidence_score: float (0.0 to 1.0)
    - reasoning: short explanation
    - sources_mentioned: int (if inferred)
    - flagged: bool (true if low quality / hallucinated)
    """
    logger.info(" Running confidence evaluation via Command R+")

    prompt = (
        "You are an insight validation agent.\n"
        "Read the following economic or business insight, and return a JSON object with:\n"
        "- confidence_score: float (0.0 to 1.0)\n"
        "- reasoning: short explanation\n"
        "- sources_mentioned: integer\n"
        "- flagged: boolean\n\n"
        "Only return the JSON object.\n\n"
        f"Insight:\n{insight_text.strip()}\n\n"
        "JSON:"
    )

    start_time = time.time()
    try:
        response = client.chat(
            model="command-r-plus-08-2024",
            temperature=0.0,
            max_tokens=500,
            message=prompt,
        )

        latency = time.time() - start_time
        api_latency_seconds.labels(service="cohere").observe(latency)
        cohere_success_total.labels(operation="confidence").inc()
        _track_cohere_tokens(response, "confidence")

        raw = response.text.strip()

        # Strip markdown block if exists
        if "```json" in raw:
            raw = raw.split("```json")[-1].strip().rstrip("```").strip()

        logger.info("✅ Confidence evaluation complete.")

        # Safely parse JSON
        return json.loads(raw)

    except Exception as e:
        latency = time.time() - start_time
        api_latency_seconds.labels(service="cohere").observe(latency)
        cohere_failure_total.labels(operation="confidence").inc()
        logger.error(f"❌ Confidence evaluation failed: {e}")
        return {
            "confidence_score": 0.0,
            "reasoning": "LLM evaluation failed or invalid JSON.",
            "sources_mentioned": 0,
            "flagged": True
        }
