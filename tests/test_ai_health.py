"""AI 키 확인: 오류 분류, 결과 기억, 동시 요청은 한 번만. author: Mal-Mi-Jal"""
import asyncio

import httpx
import pytest

from server.common import ai_health


@pytest.fixture
def live(monkeypatch):
    from server.agent import llm
    monkeypatch.setattr(llm, "is_live", lambda: True)
    monkeypatch.setattr(ai_health, "_last", None)
    monkeypatch.setattr(ai_health, "_lock", asyncio.Lock())


def _error(code: int, message: str):
    anthropic = pytest.importorskip("anthropic")
    res = httpx.Response(code, request=httpx.Request("POST", "https://example.test"))
    return anthropic.APIStatusError(f"Error code: {code} - {message}", response=res, body=None)


@pytest.mark.parametrize("code,message,want", [
    (401, "invalid x-api-key", "bad_key"), (403, "permission", "bad_key"),
    (400, "Your credit balance is too low", "limit"), (400, "You have reached your specified API usage limits", "limit"),
    (429, "rate limit", "down"), (529, "Overloaded", "down"), (400, "other", "down")])
def test_classify(code, message, want):
    assert ai_health.classify(_error(code, message)) == want


def test_missing_key_is_bad_key():
    assert ai_health.classify(TypeError("Could not resolve authentication method. Expected api_key to be set")) == "bad_key"


def test_mock_never_calls(monkeypatch):
    async def boom():
        raise AssertionError("MOCK인데 불렀다")
    monkeypatch.setattr(ai_health, "_probe", boom)
    assert asyncio.run(ai_health.check()) == "mock"


def test_result_is_remembered_and_shared(live, monkeypatch):
    calls, now, answer = [], [1000.0], ["ok"]

    async def probe():
        calls.append(1)
        await asyncio.sleep(0)
        return answer[0]
    monkeypatch.setattr(ai_health, "_probe", probe)
    monkeypatch.setattr(ai_health.time, "monotonic", lambda: now[0])

    async def run():
        assert await asyncio.gather(*(ai_health.check() for _ in range(20))) == ["ok"] * 20
        assert len(calls) == 1
        now[0] += 599; await ai_health.check(); assert len(calls) == 1
        now[0] += 2; answer[0] = "bad_key"; assert await ai_health.check() == "bad_key"; assert len(calls) == 2
        now[0] += 59; await ai_health.check(); assert len(calls) == 2
        now[0] += 2; answer[0] = "ok"; assert await ai_health.check() == "ok"; assert len(calls) == 3  # 키를 고치면 1분 안에 풀린다
    asyncio.run(run())


def test_endpoint_hides_details(live, monkeypatch):
    from fastapi.testclient import TestClient

    from server.agent import llm
    from server.app import app

    class Broken:
        def with_options(self, **_): raise _error(401, "invalid x-api-key sk-secret")
    monkeypatch.setattr(llm, "client", lambda: Broken())
    res = TestClient(app).get("/api/ai-health")  # with 없이: lifespan(워밍업·동기화)을 돌리지 않는다
    assert res.json() == {"ai": "bad_key"}
