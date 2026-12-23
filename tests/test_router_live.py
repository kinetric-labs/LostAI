"""LIVE 라우터: 답을 못 받은 말을 잡담(ignore)으로 버리지 않는다 (가짜 Anthropic 클라이언트). author: Mal-Mi-Jal"""
import asyncio
from types import SimpleNamespace as NS

import pytest

from server.agent import llm
from server.agent.router import route
from server.room import Room

THINKING = NS(type="thinking", thinking="")


def answer(label):
    return NS(stop_reason="tool_use", content=[THINKING, NS(type="tool_use", name="route", input={"label": label})])


CUT_OFF = NS(stop_reason="max_tokens", content=[THINKING])  # 생각만 하다 한도에 걸림
NO_TOOL = NS(stop_reason="end_turn", content=[NS(type="text", text="edit")])


@pytest.fixture
def live(monkeypatch):
    """live(응답) → 그 응답만 돌려주는 클라이언트를 끼운다. 보낸 인자는 돌려받은 dict에 남는다."""
    def use(resp):
        sent = {}

        async def create(**kw):
            sent.update(kw)
            return resp
        monkeypatch.setenv("AGENT_MODE", "LIVE")
        monkeypatch.setattr(llm, "client", lambda: NS(messages=NS(create=create)))
        return sent
    return use


@pytest.mark.parametrize("label", ["ignore", "edit", "command"])
def test_label_after_thinking(live, label):
    sent = live(answer(label))
    assert asyncio.run(route("담당자 서연으로 바꿔 줘", [])) == label
    assert sent["max_tokens"] >= 1024 and sent["output_config"] == {"effort": "low"}


@pytest.mark.parametrize("resp", [CUT_OFF, NO_TOOL])
def test_no_answer_is_a_failure_not_small_talk(live, resp):
    live(resp)
    with pytest.raises(RuntimeError, match=resp.stop_reason):
        asyncio.run(route("담당자 서연으로 바꿔 줘", []))


def test_failure_reaches_the_screen_and_the_next_line_still_works(live, tmp_path, monkeypatch):
    """회의방까지: 못 받은 답은 stage failed 이벤트로 남고, 다음 말은 계속 처리한다."""
    monkeypatch.setenv("EVENT_LOG_DIR", str(tmp_path))

    async def run():
        room = Room("t")
        room.start()
        live(CUT_OFF)
        await room.submit_utterance("Ines", "담당자 서연으로 바꿔 줘")
        await room.utterance_queue.join()
        live(answer("ignore"))
        await room.submit_utterance("Ines", "점심 뭐 먹지")
        await room.utterance_queue.join()
        room._worker.cancel()
        return [(e.type, e.payload.get("stage") or e.payload.get("label")) for e in room.events if e.type.startswith("agent.")]
    assert asyncio.run(run()) == [("agent.progress", "routing"), ("agent.progress", "failed"),
                                  ("agent.progress", "routing"), ("agent.routed", "ignore"), ("agent.progress", "done")]
