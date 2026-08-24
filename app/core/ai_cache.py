import asyncio
import json
import logging
from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from time import monotonic
from typing import Any, Awaitable, Callable, Generic, TypeVar, cast

from pydantic import BaseModel

from app.core.config import settings


T = TypeVar("T")
logger = logging.getLogger("uvicorn.error")


@dataclass(slots=True)
class _CacheEntry(Generic[T]):
    value: T
    expires_at: float


class AIResponseCache:
    def __init__(self, ttl_seconds: float, max_entries: int) -> None:
        self._ttl_seconds = ttl_seconds
        self._max_entries = max_entries
        self._entries: OrderedDict[str, _CacheEntry[Any]] = OrderedDict()
        self._in_flight: dict[str, asyncio.Task[Any]] = {}
        self._lock = asyncio.Lock()

    async def get_or_create(
        self,
        operation: str,
        key: str,
        factory: Callable[[], Awaitable[T]],
    ) -> T:
        if self._ttl_seconds <= 0 or self._max_entries <= 0:
            logger.info("AI result cache operation=%s status=disabled", operation)
            return await factory()

        async with self._lock:
            entry = self._entries.get(key)
            if entry is not None and entry.expires_at > monotonic():
                self._entries.move_to_end(key)
                logger.info("AI result cache operation=%s status=hit", operation)
                return self._clone(entry.value)

            if entry is not None:
                self._entries.pop(key, None)

            task = self._in_flight.get(key)
            if task is None:
                task = asyncio.create_task(
                    self._create_and_store(key, factory),
                )
                self._in_flight[key] = task
                logger.info("AI result cache operation=%s status=miss", operation)
            else:
                logger.info("AI result cache operation=%s status=shared", operation)

        result = await asyncio.shield(task)
        return self._clone(result)

    async def clear(self) -> None:
        async with self._lock:
            self._entries.clear()

    async def _create_and_store(
        self,
        key: str,
        factory: Callable[[], Awaitable[T]],
    ) -> T:
        try:
            value = await factory()

            async with self._lock:
                self._entries[key] = _CacheEntry(
                    value=self._clone(value),
                    expires_at=monotonic() + self._ttl_seconds,
                )
                self._entries.move_to_end(key)

                while len(self._entries) > self._max_entries:
                    self._entries.popitem(last=False)

            return value
        finally:
            async with self._lock:
                current_task = asyncio.current_task()
                if self._in_flight.get(key) is current_task:
                    self._in_flight.pop(key, None)

    @staticmethod
    def _clone(value: T) -> T:
        if isinstance(value, BaseModel):
            return cast(T, value.model_copy(deep=True))

        return deepcopy(value)


def build_ai_cache_key(
    *,
    operation: str,
    model: str,
    prompt: str,
    payload: BaseModel,
    response_model: type[BaseModel],
) -> str:
    cache_document = {
        "operation": operation,
        "model": model,
        "prompt": prompt,
        "payload": payload.model_dump(mode="json", exclude_none=True),
        "responseModel": (
            f"{response_model.__module__}.{response_model.__qualname__}"
        ),
    }
    canonical_json = json.dumps(
        cache_document,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return sha256(canonical_json.encode("utf-8")).hexdigest()


ai_response_cache = AIResponseCache(
    ttl_seconds=settings.openai_cache_ttl_seconds,
    max_entries=settings.openai_cache_max_entries,
)
