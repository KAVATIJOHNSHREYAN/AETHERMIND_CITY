import json
from typing import Any, Optional
import redis
from aethermind.core.config import settings


class RedisClient:
    def __init__(self) -> None:
        self._client: Optional[redis.Redis] = None

    def connect(self) -> None:
        try:
            self._client = redis.from_url(settings.REDIS_URL, decode_responses=True)
            self._client.ping()
        except Exception:
            self._client = None

    def set_json(self, key: str, value: Any, ex: int = 60) -> None:
        if self._client:
            try:
                self._client.set(key, json.dumps(value), ex=ex)
            except Exception:
                pass


redis_client = RedisClient()
