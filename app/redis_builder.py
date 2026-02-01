import redis
from app.config import REDIS_URL
from app.logger import logger

class RedisBuilder:
    @staticmethod
    def build_client() -> redis.Redis:
        """Creates and returns a Redis client."""
        logger.info(f"🔗 Connecting to Redis at {REDIS_URL}")
        return redis.from_url(REDIS_URL, decode_responses=True)
