"""회의 끝 발화가 결과 화면 이벤트를 내는지 보는 시험 (LostAI#44). MOCK, LLM 없이 돈다.

지금은 회의 끝 이벤트가 계약(`server/events.py`)에 없어서 끝내는 말을 해도 아무 일이 없다.
끝내는 말 네 가지는 `xfail(strict=True)` 로 둔다: 기능이 들어와 통과하기 시작하면 시험이 깨져서
표시를 떼라고 알려 준다. 끝내는 말이 아니라 끝을 이야기하는 말은 지금도, 기능이 들어온 뒤에도
이벤트를 내면 안 된다(보호 시험).

이벤트 이름 `meeting.closed` 는 #44 의 제안 A 이고 계약 변경이라 팀장 승인 전까지는 가안이다.
이름이 바뀌면 MEETING_END_TYPES 만 고친다.
"""
from __future__ import annotations

import asyncio
import os

import pytest

os.environ.setdefault("AGENT_MODE", "MOCK")

MEETING_END_TYPES = {"meeting.closed"}


def _events_after(text: str) -> list:
    from server.room import Room

    async def run():
        room = Room("t_meeting_end", seed="sprint")
        room.start()
        await room.submit_utterance("Ines", text)
        await room.utterance_queue.join()
        return list(room.events)

    return asyncio.run(run())


@pytest.mark.xfail(strict=True, reason="LostAI#44: 회의 끝 이벤트가 아직 없다")
@pytest.mark.parametrize("text", ["회의 종료", "마무리합시다", "오늘은 여기까지", "Let's wrap up"])
def test_end_phrase_closes_the_meeting(text):
    types = [e.type for e in _events_after(text)]
    assert MEETING_END_TYPES & set(types), f"{text!r} 뒤 이벤트: {types}"


@pytest.mark.parametrize("text", ["언제 끝나요?", "don't end yet", "아직 안 끝났어요", "회의 종료는 3시에 하죠"])
def test_talking_about_the_end_does_not_close_it(text):
    types = [e.type for e in _events_after(text)]
    assert not MEETING_END_TYPES & set(types), f"{text!r} 뒤 이벤트: {types}"
