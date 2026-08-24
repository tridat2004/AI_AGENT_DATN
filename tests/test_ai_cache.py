import asyncio
import unittest

from pydantic import BaseModel

from app.core.ai_cache import AIResponseCache, build_ai_cache_key


class ExamplePayload(BaseModel):
    value: int
    optional: str | None = None


class ExampleResponse(BaseModel):
    result: str


class AIResponseCacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_returns_cached_result_for_same_key(self) -> None:
        cache = AIResponseCache(ttl_seconds=60, max_entries=10)
        call_count = 0

        async def factory() -> ExampleResponse:
            nonlocal call_count
            call_count += 1
            return ExampleResponse(result="ok")

        first = await cache.get_or_create("test", "same-key", factory)
        second = await cache.get_or_create("test", "same-key", factory)

        self.assertEqual(call_count, 1)
        self.assertEqual(first, second)
        self.assertIsNot(first, second)

    async def test_shares_one_factory_for_concurrent_requests(self) -> None:
        cache = AIResponseCache(ttl_seconds=60, max_entries=10)
        call_count = 0

        async def factory() -> ExampleResponse:
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.01)
            return ExampleResponse(result="ok")

        results = await asyncio.gather(
            *[
                cache.get_or_create("test", "same-key", factory)
                for _ in range(5)
            ],
        )

        self.assertEqual(call_count, 1)
        self.assertEqual([item.result for item in results], ["ok"] * 5)

    async def test_refreshes_result_after_ttl(self) -> None:
        cache = AIResponseCache(ttl_seconds=0.01, max_entries=10)
        call_count = 0

        async def factory() -> ExampleResponse:
            nonlocal call_count
            call_count += 1
            return ExampleResponse(result=str(call_count))

        first = await cache.get_or_create("test", "same-key", factory)
        await asyncio.sleep(0.02)
        second = await cache.get_or_create("test", "same-key", factory)

        self.assertEqual(call_count, 2)
        self.assertEqual(first.result, "1")
        self.assertEqual(second.result, "2")

    def test_cache_key_changes_with_payload(self) -> None:
        common = {
            "operation": "test",
            "model": "test-model",
            "prompt": "test-prompt",
            "response_model": ExampleResponse,
        }

        first = build_ai_cache_key(
            payload=ExamplePayload(value=1),
            **common,
        )
        repeated = build_ai_cache_key(
            payload=ExamplePayload(value=1, optional=None),
            **common,
        )
        changed = build_ai_cache_key(
            payload=ExamplePayload(value=2),
            **common,
        )

        self.assertEqual(first, repeated)
        self.assertNotEqual(first, changed)


if __name__ == "__main__":
    unittest.main()
