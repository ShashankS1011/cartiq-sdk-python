from __future__ import annotations

import asyncio

import httpx
import pytest

from cartiq import CartIQ, CartIQError

from .conftest import Recorder, make, make_async, refusal, reply

BACKOFF = [
    ("jurisdiction_not_ready", 503),
    ("draining", 503),
    ("unavailable", 503),
    ("internal", 500),
    ("timeout", 504),
]


@pytest.mark.parametrize(("code", "status"), BACKOFF)
def test_backoff_codes_are_retried(code: str, status: int, sleeps: list[float]) -> None:
    rec = Recorder(refusal(code, status), reply({"ok": True}))
    assert dict(make(rec).describe()) == {"ok": True}
    assert len(rec.requests) == 2
    assert len(sleeps) == 1


def test_gives_up_after_max_retries(sleeps: list[float]) -> None:
    rec = Recorder(refusal("jurisdiction_not_ready", 503))
    with pytest.raises(CartIQError) as info:
        make(rec, max_retries=2).describe()
    assert info.value.code == "jurisdiction_not_ready"
    assert info.value.retry == "backoff"
    assert len(rec.requests) == 3
    assert len(sleeps) == 2


def test_max_retries_zero_disables_retries(sleeps: list[float]) -> None:
    rec = Recorder(refusal("draining", 503))
    with pytest.raises(CartIQError):
        make(rec, max_retries=0).describe()
    assert len(rec.requests) == 1


def test_per_call_max_retries(sleeps: list[float]) -> None:
    rec = Recorder(refusal("draining", 503))
    with pytest.raises(CartIQError):
        make(rec, max_retries=5).describe(request_options={"max_retries": 1})
    assert len(rec.requests) == 2


def test_exponential_backoff(sleeps: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("cartiq._client.random.random", lambda: 1.0)
    with pytest.raises(CartIQError):
        make(Recorder(refusal("draining", 503)), max_retries=6).describe()
    assert sleeps == [0.5, 1.0, 2.0, 4.0, 8.0, 8.0]


def test_backoff_jitter_stays_in_range(sleeps: list[float]) -> None:
    with pytest.raises(CartIQError):
        make(Recorder(refusal("draining", 503)), max_retries=3).describe()
    for wait, base in zip(sleeps, [0.5, 1.0, 2.0], strict=True):
        assert base / 2 <= wait <= base


def test_retry_after_is_honoured(sleeps: list[float]) -> None:
    rec = Recorder(refusal("rate_limited", 429, {"retry-after": "3"}), reply({"ok": True}))
    assert dict(make(rec).describe()) == {"ok": True}
    assert sleeps == [3.0]


def test_after_header_without_header_backs_off(sleeps: list[float]) -> None:
    rec = Recorder(refusal("quota_unavailable", 503), reply({"ok": True}))
    assert dict(make(rec).describe()) == {"ok": True}
    assert len(sleeps) == 1
    assert 0.25 <= sleeps[0] <= 0.5


def test_long_retry_after_is_not_waited_for(sleeps: list[float]) -> None:
    rec = Recorder(refusal("app_budget_exhausted", 429, {"retry-after": "3600"}))
    with pytest.raises(CartIQError) as info:
        make(rec, max_retry_delay=10).describe()
    assert info.value.code == "app_budget_exhausted"
    assert info.value.retry == "after_header"
    assert info.value.retry_after == 3600
    assert len(rec.requests) == 1
    assert sleeps == []


@pytest.mark.parametrize(
    ("code", "status"),
    [("quota_exhausted", 429), ("invalid_key", 401), ("capability_unavailable", 503)],
)
def test_never_and_after_publication_are_not_retried(
    code: str, status: int, sleeps: list[float]
) -> None:
    rec = Recorder(refusal(code, status, {"retry-after": "1"}))
    with pytest.raises(CartIQError) as info:
        make(rec, max_retries=5).describe()
    assert info.value.code == code
    assert len(rec.requests) == 1
    assert sleeps == []


def test_connection_errors_are_retried(sleeps: list[float]) -> None:
    rec = Recorder(httpx.ConnectError("reset"), reply({"ok": True}))
    assert dict(make(rec).describe()) == {"ok": True}
    assert len(rec.requests) == 2


def test_async_retries(sleeps: list[float]) -> None:
    rec = Recorder(
        refusal("rate_limited", 429, {"retry-after": "2"}),
        refusal("draining", 503),
        reply({"ok": True}),
    )

    async def run() -> object:
        async with make_async(rec) as c:
            return await c.describe()

    assert asyncio.run(run()) == {"ok": True}
    assert len(rec.requests) == 3
    assert sleeps[0] == 2.0
    assert len(sleeps) == 2


def test_async_never_is_not_retried(sleeps: list[float]) -> None:
    rec = Recorder(refusal("quota_exhausted", 429))

    async def run() -> None:
        async with make_async(rec, max_retries=4) as c:
            await c.describe()

    with pytest.raises(CartIQError):
        asyncio.run(run())
    assert len(rec.requests) == 1
    assert sleeps == []


def test_custom_http_client_is_used_for_retry_and_remains_caller_owned(sleeps: list[float]) -> None:
    rec = Recorder(refusal("draining", 503), reply({"ok": True}))
    client = httpx.Client(transport=httpx.MockTransport(rec))
    cartiq = CartIQ(api_key="test-key", base_url="https://api.example.com", http_client=client)
    assert dict(cartoq.describe()) == {"ok": True}
    assert len(rec.requests) == 2
    cartiq.close()
    assert not client.is_closed
    client.close()
