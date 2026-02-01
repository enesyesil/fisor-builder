import os
import json
import hashlib
from datetime import datetime
from typing import Optional, Protocol
from app.config import REDIS_URL, CACHE_TTL
from app.logger import logger
from app.metrics import cache_operations_total, cache_hit_total
from app.redis_builder import RedisBuilder

CACHE_FILE = "fisor_cache.json"


class CacheBackend(Protocol):
    """Protocol defining the cache interface."""
    def get(self, key: str) -> Optional[dict]: ...
    def set(self, key: str, value: dict, ttl: int = CACHE_TTL) -> None: ...
    def exists(self, key: str) -> bool: ...


class RedisCache:
    """Redis-backed cache implementation."""
    
    def __init__(self, redis_url: str = None):
        # redis_url arg is kept for compatibility but we use the builder which uses config
        self.client = RedisBuilder.build_client()
        self._prefix = "fisor:"
    
    def _key(self, key: str) -> str:
        return f"{self._prefix}{key}"
    
    def get(self, key: str) -> Optional[dict]:
        try:
            cache_operations_total.labels(operation="get", backend="redis").inc()
            data = self.client.get(self._key(key))
            if data:
                cache_hit_total.labels(hit="true").inc()
                return json.loads(data)
            cache_hit_total.labels(hit="false").inc()
            return None
        except Exception as e:
            logger.error(f"❌ Redis get failed: {e}")
            return None
    
    def set(self, key: str, value: dict, ttl: int = CACHE_TTL) -> None:
        try:
            cache_operations_total.labels(operation="set", backend="redis").inc()
            self.client.setex(self._key(key), ttl, json.dumps(value))
        except Exception as e:
            logger.error(f"❌ Redis set failed: {e}")
    
    def exists(self, key: str) -> bool:
        try:
            return bool(self.client.exists(self._key(key)))
        except Exception as e:
            logger.error(f"❌ Redis exists failed: {e}")
            return False


class JsonFileCache:
    """JSON file-backed cache implementation (fallback)."""
    
    def __init__(self, cache_file: str = CACHE_FILE):
        self.cache_file = cache_file
        self._cache: Optional[dict] = None
        logger.info(f"📁 JSON file cache: {cache_file}")
    
    def _load(self) -> dict:
        if self._cache is not None:
            return self._cache
        if os.path.exists(self.cache_file):
            with open(self.cache_file, "r") as f:
                self._cache = json.load(f)
        else:
            self._cache = {}
        return self._cache
    
    def _save(self) -> None:
        if self._cache is not None:
            with open(self.cache_file, "w") as f:
                json.dump(self._cache, f, indent=2)
    
    def get(self, key: str) -> Optional[dict]:
        cache_operations_total.labels(operation="get", backend="json").inc()
        cache = self._load()
        if key in cache:
            cache_hit_total.labels(hit="true").inc()
            return cache.get(key)
        cache_hit_total.labels(hit="false").inc()
        return None
    
    def set(self, key: str, value: dict, ttl: int = CACHE_TTL) -> None:
        cache_operations_total.labels(operation="set", backend="json").inc()
        cache = self._load()
        cache[key] = value
        self._save()
    
    def exists(self, key: str) -> bool:
        cache = self._load()
        return key in cache


# Global cache instance (lazy initialized)
_cache_instance: Optional[CacheBackend] = None


def get_cache() -> CacheBackend:
    """Returns the cache backend (Redis if configured, else JSON fallback)."""
    global _cache_instance
    if _cache_instance is None:
        if REDIS_URL:
            try:
                _cache_instance = RedisCache()
            except Exception as e:
                logger.warning(f"⚠️ Redis unavailable, falling back to JSON: {e}")
                _cache_instance = JsonFileCache()
        else:
            _cache_instance = JsonFileCache()
    return _cache_instance


# Legacy API compatibility
def get_query_hash(query: str) -> str:
    """Generate a hash key for a query."""
    return hashlib.md5(query.encode()).hexdigest()


def load_cache() -> dict:
    """Legacy: Load entire cache (only works with JSON backend)."""
    cache = get_cache()
    if isinstance(cache, JsonFileCache):
        return cache._load()
    # For Redis, return empty dict (use get_cached_result instead)
    return {}


def save_cache(cache: dict) -> None:
    """Legacy: Save entire cache (only works with JSON backend)."""
    backend = get_cache()
    if isinstance(backend, JsonFileCache):
        backend._cache = cache
        backend._save()


def get_cached_result(query: str, cache: dict = None) -> dict:
    """Get cached result for a query."""
    key = get_query_hash(query)
    backend = get_cache()
    result = backend.get(key)
    return result if result else {}


def store_result(query: str, result: dict, cache: dict = None) -> None:
    """Store a result in cache."""
    key = get_query_hash(query)
    backend = get_cache()
    value = {
        "query": query,
        "snippet": result.get("snippet", ""),
        "structured_data": result.get("structured_data", []),
        "confidence_score": result.get("confidence_score", 0),
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    backend.set(key, value, CACHE_TTL)
