import redis.asyncio as aioredis
from config import settings

redis = None

async def get_redis():
    global redis
    if redis is None:
        redis = aioredis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    return redis

async def get_cached(key: str):
    r = await get_redis()
    return await r.get(key)

async def set_cached(key: str, value: str, ttl: int = None):
    r = await get_redis()
    ttl = ttl or settings.CACHE_TTL_SECONDS
    await r.set(key, value, ex=ttl)
