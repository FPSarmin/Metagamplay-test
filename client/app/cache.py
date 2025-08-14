from cachetools import TTLCache
from datetime import timedelta
import logging


items_cache = TTLCache(maxsize=50, ttl=timedelta(minutes=10).total_seconds())

account_cache = TTLCache(maxsize=10, ttl=timedelta(minutes=5).total_seconds())

def clear_cache():
    items_cache.clear()
    account_cache.clear()