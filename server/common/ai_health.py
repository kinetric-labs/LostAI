"""AI 키가 살아 있는지 확인 (GET /api/ai-health). author: Mal-Mi-Jal

키가 만료되거나 한도를 다 쓰면 누가 말해 보기 전에는 아무도 몰랐다(12-28). 라우터 모델을 출력 1토큰으로 한 번 불러 본다.
모델 목록 조회는 공짜지만 한도를 다 쓴 것을 못 잡아서 실제로 부른다.
- 누구나 부를 수 있는 주소라 결과를 기억한다: 정상 10분, 이상 1분. 동시에 물어도 호출은 한 번.
- 키나 오류 원문은 내보내지 않는다 (원문은 서버 로그).
"""
from __future__ import annotations

import asyncio
import logging
import re
import time

log = logging.getLogger("uvicorn.error")

OK_TTL_SEC = 600.0
BAD_TTL_SEC = 60.0

_lock = asyncio.Lock()
_last: tuple[float, str] | None = None


def classify(e: Exception) -> str:
    """오류 → bad_key(키 만료·권한) | limit(한도·잔액) | down(붐빔·시간 초과·그 밖)."""
    code = getattr(e, "status_code", None)
    if code in (401, 403):
        return "bad_key"
    if code == 402 or re.search(r"credit balance|usage limit", str(e), re.I):
        return "limit"
    if code is None and re.search(r"api_key|authentication", str(e), re.I):  # 키 변수가 비어 있으면 SDK가 부르기 전에 막는다
        return "bad_key"
    return "down"


async def _probe() -> str:
    from server.agent import llm
    try:
        await llm.client().with_options(timeout=10.0, max_retries=1).messages.create(
            model=llm.ROUTER_MODEL, max_tokens=1, messages=[{"role": "user", "content": "ok"}])
        return "ok"
    except Exception as e:
        status = classify(e)
        log.warning("AI health: %s (%s)", status, str(e)[:200])
        return status


async def check() -> str:
    """ok | mock | bad_key | limit | down"""
    global _last
    from server.agent import llm
    if not llm.is_live():
        return "mock"
    async with _lock:
        if _last and time.monotonic() - _last[0] < (OK_TTL_SEC if _last[1] == "ok" else BAD_TTL_SEC):
            return _last[1]
        status = await _probe()
        _last = (time.monotonic(), status)
        return status
