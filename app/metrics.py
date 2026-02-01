from prometheus_client import Counter, Histogram, Gauge

# ============================================================
# Builder Pipeline Metrics
# ============================================================

builder_runs_total = Counter(
    "fisor_builder_runs_total", "Total number of builder runs executed"
)

builder_subqueries_total = Counter(
    "fisor_subqueries_generated_total", "Total number of subqueries generated"
)

builder_duration_seconds = Histogram(
    "fisor_builder_duration_seconds", "Total time taken to complete builder pipeline"
)

# ============================================================
# API Call Metrics
# ============================================================

perplexity_success_total = Counter(
    "fisor_perplexity_success_total", "Successful Perplexity API calls"
)

perplexity_failure_total = Counter(
    "fisor_perplexity_failure_total", "Failed Perplexity API calls"
)

cohere_success_total = Counter(
    "fisor_cohere_success_total", "Successful Cohere API calls",
    ["operation"]  # subquery_gen, extract, confidence
)

cohere_failure_total = Counter(
    "fisor_cohere_failure_total", "Failed Cohere API calls",
    ["operation"]  # subquery_gen, extract, confidence
)

api_latency_seconds = Histogram(
    "fisor_api_latency_seconds", "API call latency in seconds",
    ["service"],  # cohere, perplexity
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0]
)

# ============================================================
# Token Usage Metrics
# ============================================================

cohere_tokens_total = Counter(
    "fisor_cohere_tokens_total", "Total tokens used in Cohere API calls",
    ["operation", "type"]  # (subquery_gen|extract|confidence), (input|output)
)

perplexity_tokens_total = Counter(
    "fisor_perplexity_tokens_total", "Total tokens used in Perplexity API calls",
    ["type"]  # prompt, completion
)

# ============================================================
# Cache Metrics
# ============================================================

cache_operations_total = Counter(
    "fisor_cache_operations_total", "Cache operations",
    ["operation", "backend"]  # (get|set), (redis|json)
)

cache_hit_total = Counter(
    "fisor_cache_hit_total", "Cache hits vs misses",
    ["hit"]  # true, false
)

# ============================================================
# Dataset Validation Metrics
# ============================================================

dataset_validation_counter = Counter(
    "dataset_validation_total",
    "Total number of dataset validations",
    ["valid"]
)

dataset_validation_gauge = Gauge(
    "dataset_validation_metric",
    "Validation metric values",
    ["metric"]
)
