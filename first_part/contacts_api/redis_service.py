import os
import pickle

import redis
from dotenv import load_dotenv

load_dotenv()

redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", 6379)),
    db=0,
)

CACHE_EXPIRE_SECONDS = 900


def get_cached_user(email: str):
    cached = redis_client.get(f"user:{email}")
    if cached:
        return pickle.loads(cached)
    return None


def set_cached_user(email: str, user) -> None:
    redis_client.set(f"user:{email}", pickle.dumps(user), ex=CACHE_EXPIRE_SECONDS)


def invalidate_cached_user(email: str) -> None:
    redis_client.delete(f"user:{email}")