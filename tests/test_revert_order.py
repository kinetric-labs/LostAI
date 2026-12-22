"""되돌리기 순서와 새로고침 회의록. author: Mal-Mi-Jal"""
import asyncio

from server.room import KEEP_ON_CONNECT, RECENT_EVENTS_ON_CONNECT, Room


def cell(room):
    return room.state.docs["board"].rows[0].cells["추정"]


def set_cell(room, value):
    row = room.state.docs["board"].rows[0].row_id
    return room.changes.propose([{"op": "set_cell", "doc": "board", "row": row, "column": "추정", "value": value}], "Ines")


def test_older_change_cannot_jump_over_a_live_one():
    async def run():
        room = Room("t", seed="sprint")
        start = cell(room)
        c1, c2, c3 = [await set_cell(room, v) for v in (11, 12, 13)]
        anchor = c1.targets[0]
        assert await room.changes.revert(c3.change_id, "Ines") is None
        assert cell(room) == 12 and room.state.provenance[anchor] == c2.change_id  # 살아 있는 c2가 다시 주인
        assert await room.changes.revert(c1.change_id, "Ines")  # c2가 살아 있으니 거절
        assert cell(room) == 12
        assert await room.changes.revert(c2.change_id, "Ines") is None
        assert await room.changes.revert(c1.change_id, "Ines") is None
        assert cell(room) == start and anchor not in room.state.provenance
    asyncio.run(run())


def test_undo_resolve_after_earlier_question_is_gone():
    async def run():
        room = Room("t", seed="sprint")
        opened = [await room.changes.propose([{"op": "open_conflict", "topic": t, "positions": []}], "Ines") for t in "AB"]
        b = room.state.conflicts[1].conflict_id
        done = await room.changes.propose([{"op": "resolve_conflict", "conflict": b, "resolution": "ok"}], "Ines")
        assert await room.changes.revert(opened[0].change_id, "Ines") is None
        assert await room.changes.revert(done.change_id, "Ines") is None
        assert [(c.topic, c.resolved) for c in room.state.conflicts] == [("B", False)]
    asyncio.run(run())


def test_snapshot_keeps_every_line_of_a_long_meeting():
    async def run():
        room = Room("t", seed="sprint")
        for i in range(120):
            for _ in range(8):
                await room.submit_utterance("Ines", "말하는 중", final=False)
            await room.submit_utterance("Ines", f"{i}번째 줄")
            await room.emit("agent.progress", "agent", {}, {"stage": "done"})
        ev = room.snapshot()["events"]
        assert [e["payload"]["text"] for e in ev if e["type"] == "utterance.final"] == [f"{i}번째 줄" for i in range(120)]
        old = [e for e in ev if e["seq"] <= len(room.events) - RECENT_EVENTS_ON_CONNECT]
        assert old and all(e["type"] in KEEP_ON_CONNECT for e in old)
        assert [e["seq"] for e in ev] == sorted(e["seq"] for e in ev)
    asyncio.run(run())
