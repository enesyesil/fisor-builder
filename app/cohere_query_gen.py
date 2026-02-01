import time
import cohere
from app.config import COHERE_API_KEY
from app.metrics import (
    builder_subqueries_total,
    cohere_success_total,
    cohere_failure_total,
    cohere_tokens_total,
    api_latency_seconds
)
from app.logger import logger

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


def generate_subqueries(prompt: str, count: int = 4) -> list[str]:
    """
    Use Cohere Command R+ to generate subqueries from a user prompt.
    Returns a list of subqueries (str).
    """
    logger.info(" Generating subqueries via Cohere Command R+")

    system_msg = (
        "You're a research planner. Break the user's prompt into multiple specific web search queries "
        "that can be run independently to gather data for a report. Keep them short and relevant."
    )

    start_time = time.time()
    try:
        chat = client.chat(
            model="command-r-plus-08-2024",
            temperature=0.3,
            max_tokens=300,
            message=prompt,
            preamble=system_msg
        )

        latency = time.time() - start_time
        api_latency_seconds.labels(service="cohere").observe(latency)
        cohere_success_total.labels(operation="subquery_gen").inc()
        _track_cohere_tokens(chat, "subquery_gen")

        raw_output = chat.text.strip()
        subqueries = [line.lstrip("-•1234567890. ").strip() for line in raw_output.split("\n") if line.strip()]
        
        builder_subqueries_total.inc(len(subqueries))
        logger.info(f" Subqueries generated: {subqueries[:count]}")
        return subqueries[:count]

    except Exception as e:
        latency = time.time() - start_time
        api_latency_seconds.labels(service="cohere").observe(latency)
        cohere_failure_total.labels(operation="subquery_gen").inc()
        logger.error(f"❌ Cohere subquery generation failed: {e}")
        return []


def regenerate_subquery(query: str) -> str:
    """
    Reformulates a failed query into a new variation using Cohere.
    """
    logger.info(f"♻️ Reformulating query: {query}")
    prompt = f"Rewrite this web search query using different phrasing: \"{query}\""

    start_time = time.time()
    try:
        chat = client.chat(
            model="command-r-plus-08-2024",
            temperature=0.4,
            max_tokens=100,
            message=prompt
        )
        
        latency = time.time() - start_time
        api_latency_seconds.labels(service="cohere").observe(latency)
        cohere_success_total.labels(operation="regenerate").inc()
        _track_cohere_tokens(chat, "regenerate")
        
        reformulated = chat.text.strip().strip('"')
        logger.info(f" Reformulated query: {reformulated}")
        return reformulated
    except Exception as e:
        latency = time.time() - start_time
        api_latency_seconds.labels(service="cohere").observe(latency)
        cohere_failure_total.labels(operation="regenerate").inc()
        logger.error(f"❌ Cohere query regeneration failed: {e}")
        return query  # fallback
