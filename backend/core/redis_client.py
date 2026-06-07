"""
Redis 客户端模块 - 封装 Redis 连接，提供缓存读写和 Pub/Sub 功能。
"""

import redis.asyncio as aioredis
from backend.config import get_settings

settings = get_settings()
_pool = None


async def get_redis() -> aioredis.Redis:
    """获取 Redis 连接（懒加载，自动重连）"""
    global _pool
    if _pool is None:
        _pool = aioredis.ConnectionPool.from_url(settings.REDIS_URL, max_connections=20, decode_responses=True)
    return aioredis.Redis(connection_pool=_pool)


async def cache_set(key: str, value: str, ttl: int = 60) -> None:
    """写入缓存并设置过期时间（默认 60 秒）"""
    r = await get_redis()
    await r.set(key, value, ex=ttl)


async def cache_get(key: str) -> str | None:
    """从缓存读取字符串值"""
    r = await get_redis()
    return await r.get(key)


async def pubsub_publish(channel: str, message: str) -> None:
    """向指定频道发布消息"""
    r = await get_redis()
    await r.publish(channel, message)
