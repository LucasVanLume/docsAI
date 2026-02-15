from cachetools import TTLCache

# Cache up to 100 items for 1 hour (3600 seconds)
# This prevents "stale" answers if HUs are updated frequently.
response_cache = TTLCache(maxsize=100, ttl=3600)

def get_cached_response(query: str):
    return response_cache.get(query)

def set_cached_response(query: str, response: dict):
    response_cache[query] = response
