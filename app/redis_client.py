import redis.asyncio as redis
from typing import Optional
from app.config import settings


class RedisClient:
    def __init__(self):
        self.redis: Optional[redis.Redis] = None
    
    async def init_redis(self):
        self.redis = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
    
    async def close_redis(self):
        if self.redis:
            await self.redis.close()
    
    async def get_vote_count(self, poll_id: int, option_id: int) -> int:
        key = f"poll:{poll_id}:option:{option_id}:votes"
        count = await self.redis.get(key)
        return int(count) if count else 0
    
    async def increment_vote_count(self, poll_id: int, option_id: int) -> int:
        key = f"poll:{poll_id}:option:{option_id}:votes"
        return await self.redis.incr(key)
    
    async def set_vote_count(self, poll_id: int, option_id: int, count: int):
        key = f"poll:{poll_id}:option:{option_id}:votes"
        await self.redis.set(key, count)
    
    async def get_total_votes(self, poll_id: int) -> int:
        key = f"poll:{poll_id}:total_votes"
        count = await self.redis.get(key)
        return int(count) if count else 0
    
    async def increment_total_votes(self, poll_id: int) -> int:
        key = f"poll:{poll_id}:total_votes"
        return await self.redis.incr(key)
    
    async def set_total_votes(self, poll_id: int, count: int):
        key = f"poll:{poll_id}:total_votes"
        await self.redis.set(key, count)
    
    async def has_user_voted(self, poll_id: int, user_id: Optional[int]) -> bool:
        if user_id:
            key = f"poll:{poll_id}:user:{user_id}:voted"
            return await self.redis.exists(key) == 1
        return False
    
    async def set_user_voted(self, poll_id: int, user_id: Optional[int], expire_seconds: int = 86400):
        if user_id:
            key = f"poll:{poll_id}:user:{user_id}:voted"
            await self.redis.setex(key, expire_seconds, "1")
    
    async def has_ip_voted(self, poll_id: int, ip_address: str) -> bool:
        key = f"poll:{poll_id}:ip:{ip_address}:voted"
        return await self.redis.exists(key) == 1
    
    async def set_ip_voted(self, poll_id: int, ip_address: str, expire_seconds: int = 86400):
        key = f"poll:{poll_id}:ip:{ip_address}:voted"
        await self.redis.setex(key, expire_seconds, "1")
    
    async def rate_limit_check(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        redis_key = f"rate_limit:{key}"
        current = await self.redis.get(redis_key)
        if current is None:
            await self.redis.setex(redis_key, window_seconds, 1)
            return True
        if int(current) >= limit:
            return False
        await self.redis.incr(redis_key)
        return True
    
    async def delete_poll_cache(self, poll_id: int):
        keys = await self.redis.keys(f"poll:{poll_id}:*")
        if keys:
            await self.redis.delete(*keys)


redis_client = RedisClient()
