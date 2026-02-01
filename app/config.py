# app/config.py
import os
from dotenv import load_dotenv

load_dotenv()

PERPLEXITY_API_KEY = os.getenv("PERPLEXITY_API_KEY")
COHERE_API_KEY = os.getenv("COHERE_API_KEY")

# Redis configuration (optional - falls back to JSON cache)
REDIS_URL = os.getenv("REDIS_URL")  # e.g., redis://localhost:6379
CACHE_TTL = int(os.getenv("CACHE_TTL", "86400"))  # 24 hours default

DEFAULT_LOCATION = {
    "city": "Toronto",
    "country": "CA"
}