import os
import sys
import time
import json
import shutil
from app.cache_manager import get_cache, JsonFileCache, RedisCache, CACHE_FILE
from app.metrics import cache_operations_total, cache_hit_total
from prometheus_client import REGISTRY

def test_json_fallback():
    print("Testing JSON Fallback...")
    # Ensure REDIS_URL is not set
    if "REDIS_URL" in os.environ:
        del os.environ["REDIS_URL"]
    
    # Remove existing cache file for clean test
    if os.path.exists(CACHE_FILE):
        os.remove(CACHE_FILE)

    cache = get_cache()
    if not isinstance(cache, JsonFileCache):
        print(f"FAILED: Expected JsonFileCache, got {type(cache)}")
        return False
    
    # Test Set
    cache.set("test_key", {"foo": "bar"})
    if not os.path.exists(CACHE_FILE):
        print("FAILED: JSON file not created")
        return False
    
    # Test Get
    val = cache.get("test_key")
    if val != {"foo": "bar"}:
        print(f"FAILED: Expected {{'foo': 'bar'}}, got {val}")
        return False
    
    print("PASSED: JSON Fallback")
    return True

def test_metrics():
    print("Testing Metrics...")
    # metrics are global, so we just check if they exist in registry and increment
    
    before = 0
    # access internal counter value (a bit hacky but for verification)
    # Actually, we can just export registry
    
    cache_operations_total.labels(operation="get", backend="json").inc()
    
    found = False
    for metric in REGISTRY.collect():
        # print(f" - {metric.name}")
        if metric.name == "fisor_cache_operations":
            for sample in metric.samples:
                # print(f"   Value: {sample.name} {sample.labels} = {sample.value}")
                if sample.labels['operation'] == 'get' and sample.labels['backend'] == 'json':
                    if sample.value > 0:
                        found = True
    
    if not found:
        print("FAILED: Metric fisor_cache_operations_total not found or not incremented")
        return False
        
    print("PASSED: Metrics")
    return True

def test_redis_cache():
    print("Testing Redis Cache...")
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url:
        print("SKIPPING: REDIS_URL not set")
        return True

    cache = get_cache()
    if not isinstance(cache, RedisCache):
        # Depending on configuration, it might fallback if connection fails, but here we expect it to work if we are testing
        # actually get_cache falls back on init failure.
        print(f"WARNING: Expected RedisCache, got {type(cache)}. Check if Redis is running.")
        return False
    
    # Test Set
    cache.set("test_redis_key", {"foo": "redis"})
    
    # Test Get
    val = cache.get("test_redis_key")
    if val != {"foo": "redis"}:
        print(f"FAILED: Expected {{'foo': 'redis'}}, got {val}")
        return False
        
    print("PASSED: Redis Cache")
    return True

def main():
    if "REDIS_URL" not in os.environ:
        if not test_json_fallback():
            sys.exit(1)
    else:
        if not test_redis_cache():
            sys.exit(1)
    
    if not test_metrics():
        sys.exit(1)
        
    print("All tests passed!")

if __name__ == "__main__":
    main()
