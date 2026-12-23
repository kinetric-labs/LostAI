"""원본 문서 모드: 원본 읽기 → 칸·문단 단위 쓰기 → 되돌리기 → 리셋 복원 (가짜 Google). author: Mal-Mi-Jal

가짜 Docs는 문단 목록을 실제 Docs처럼 한 줄 문자열(인덱스 1부터)로 다루며 insertText·deleteContentRange·
updateParagraphStyle만 흉내 낸다. 리셋 복원 뒤 문단(서식·글)이 원본과 똑같은지 본다.
"""
import copy
import re

import pytest

from server.ops.engine import apply_op, revert_diff
from server.sync import google_source as gsrc


# ---------------------------------------------------------------- 가짜 Google

class Req:
    def __init__(self, r):
        self.r = r

    def execute(self):
        return self.r


class FakeDocs:
    """실제 Docs처럼 문단 서식을 그 문단 끝 줄바꿈에 붙여 둔다.
    - 글을 넣으면 새 줄바꿈은 넣은 자리 문단의 서식을 받는다
    - 줄바꿈을 지우면 그 서식도 사라지고, 합쳐진 문단은 살아남은 (뒤) 줄바꿈의 서식을 갖는다"""

    def __init__(self, paras):
        self.flat = "".join(t + "\n" for _, t in paras)  # 인덱스 1 = flat[0]
        self.styles = [st for st, _ in paras]           # 줄바꿈 순서대로

    @property
    def paras(self):
        return [[st, t] for st, t in zip(self.styles, self.flat.split("\n")[:-1])]

    def _nl_index(self, flat_i):
        """flat_i 위치 글자가 속한 문단 번호 (= 그 뒤 첫 줄바꿈의 번호)."""
        return self.flat[:flat_i].count("\n")

    def get(self, documentId, includeTabsContent=False, fields=None):
        content, pos = [], 1
        for style, text in self.paras:
            end = pos + len(text) + 1
            content.append({"startIndex": pos, "endIndex": end, "paragraph": {
                "paragraphStyle": {"namedStyleType": style},
                "elements": [{"textRun": {"content": text + "\n"}}]}})
            pos = end
        return Req({"tabs": [{"tabProperties": {"tabId": "t.0", "title": "Tab 1"},
                              "documentTab": {"body": {"content": content}}}]})

    def batchUpdate(self, documentId, body):
        for r in body["requests"]:
            (kind, b), = r.items()
            if kind == "insertText":
                i, text = b["location"]["index"] - 1, b["text"]
                assert 0 <= i <= len(self.flat) - 1, "마지막 줄바꿈 뒤에는 못 넣는다"
                k = self._nl_index(i)
                self.styles[k:k] = [self.styles[k]] * text.count("\n")
                self.flat = self.flat[:i] + text + self.flat[i:]
            elif kind == "deleteContentRange":
                s, e = b["range"]["startIndex"] - 1, b["range"]["endIndex"] - 1
                assert 0 <= s <= e <= len(self.flat) - 1, "마지막 줄바꿈은 지울 수 없다"
                k = self._nl_index(s)
                del self.styles[k:k + self.flat[s:e].count("\n")]
                self.flat = self.flat[:s] + self.flat[e:]
            elif kind == "updateParagraphStyle":
                s, e = b["range"]["startIndex"] - 1, b["range"]["endIndex"] - 1
                for k in range(self._nl_index(s), self._nl_index(max(s, e - 1)) + 1):
                    self.styles[k] = b["paragraphStyle"]["namedStyleType"]
            elif kind == "updateTextStyle":
                s, e = b["range"]["startIndex"], b["range"]["endIndex"]
                assert 1 <= s <= e <= len(self.flat) + 1
        return Req({})


class FakeSheets:
    """칸 = {v: 보이는 값, f: 수식, note, bg: 배경(backgroundColorStyle 모양), fmt: 그 밖의 서식, spill: 배열 수식이 채운 칸}.
    실제 API처럼: 0인 색 성분은 빠지고(검정 = {}), 배열 수식이 채운 칸은 userEnteredValue가 없고, 새 행은 이웃 행의 서식을 받는다."""

    def __init__(self, grid, title="시트1"):
        self.grid = [[{"v": v} for v in row] for row in grid]
        self.title, self.tab = "WBS 원본", title

    @staticmethod
    def _out(c):
        v = c["v"]
        val = ({"formulaValue": c["f"]} if c.get("f") else {} if v == "" or c.get("spill")
               else {"stringValue" if isinstance(v, str) else "numberValue": v})
        fmt = dict(c.get("fmt") or {})
        if c.get("bg") is not None:
            fmt.update(backgroundColorStyle=c["bg"], backgroundColor=c["bg"].get("rgbColor", {"red": 0.5}))
        return {**({"userEnteredValue": val} if val else {}), **({"note": c["note"]} if c.get("note") else {}),
                **({"userEnteredFormat": fmt} if fmt else {})}

    def _check(self, rng):
        quoted = "'" + self.tab.replace("'", "''") + "'"
        assert rng.startswith(quoted) and rng[len(quoted):len(quoted) + 1] in ("", "!"), f"400 Unable to parse range: {rng}"
        return rng[len(quoted) + 1:]

    def get(self, spreadsheetId, fields=None, ranges=None):
        rows = self.grid
        if ranges:
            m = re.fullmatch(r"(\d+):(\d+)", self._check(ranges[0]))
            if m:
                rows = self.grid[int(m[1]) - 1:int(m[2])]
        return Req({"properties": {"title": self.title},
                    "sheets": [{"properties": {"title": self.tab, "sheetId": 0, "gridProperties": {"rowCount": len(self.grid)}},
                                "data": [{"rowData": [{"values": [self._out(c) for c in row]} for row in rows]}]}]})

    def values(self):
        outer = self

        class V:
            def get(self, spreadsheetId, range, valueRenderOption=None, dateTimeRenderOption="SERIAL_NUMBER"):
                outer._check(range)
                return Req({"values": [[c["shown"] if "shown" in c and dateTimeRenderOption == "FORMATTED_STRING" else c["v"]
                                        for c in row] for row in outer.grid]})
        return V()

    def batchUpdate(self, spreadsheetId, body):
        for r in body["requests"]:
            (kind, b), = r.items()
            if kind == "insertDimension":
                at = b["range"]["startIndex"]
                near = self.grid[at - 1] if b["inheritFromBefore"] else self.grid[at]
                self.grid.insert(at, [{"v": "", **{k: c[k] for k in ("bg", "fmt") if c.get(k)}} for c in near])
            elif kind == "deleteDimension":
                del self.grid[b["range"]["startIndex"]]
            elif kind == "updateCells":
                fields = b["fields"].split(",")
                if "range" in b:  # rows가 덮지 않는 칸은 비운다
                    r0, c0 = b["range"]["startRowIndex"], 0
                    for tgt in self.grid[r0]:
                        self._put(tgt, {}, fields)
                else:
                    r0, c0 = b["start"]["rowIndex"], b["start"]["columnIndex"]
                for k, cell in enumerate(b["rows"][0]["values"]):
                    self._put(self.grid[r0][c0 + k], cell, fields)
        return Req({})

    @staticmethod
    def _put(tgt, cell, fields):
        fmt = cell.get("userEnteredFormat", {})
        rgb = lambda c: None if c is None else {"rgbColor": c}
        if "userEnteredValue" in fields:
            v = cell.get("userEnteredValue", {})
            tgt["f"] = v.get("formulaValue")
            tgt["v"] = next(iter(v.values())) if v else ""
        if "note" in fields:
            tgt["note"] = cell.get("note", "")
        if "userEnteredFormat" in fields:
            tgt["bg"] = fmt.get("backgroundColorStyle", rgb(fmt.get("backgroundColor")))
            tgt["fmt"] = {k: v for k, v in fmt.items() if not k.startswith("backgroundColor")}
        if "userEnteredFormat.backgroundColor" in fields:
            tgt["bg"] = rgb(fmt.get("backgroundColor"))
        if "userEnteredFormat.backgroundColorStyle" in fields:
            tgt["bg"] = fmt.get("backgroundColorStyle")

    def view(self):
        return [[c["v"] for c in row] for row in self.grid]


ORIGINAL_DOC = [
    ("TITLE", "모바일 주문 앱 v1.0 — 프로젝트 계획"),
    ("HEADING_2", "목표"), ("NORMAL_TEXT", "1월 14일 출시"),
    ("HEADING_2", "범위"), ("NORMAL_TEXT", "- 메뉴 조회·주문·결제"), ("NORMAL_TEXT", "- 소셜 로그인"),
    ("HEADING_2", "리스크"), ("NORMAL_TEXT", "- PG 연동 일정이 계약에 달려 있음"), ("NORMAL_TEXT", ""),
]
ORIGINAL_SHEET = [["작업", "WBS", "담당", "기간(일)", "상태"],
                  ["요구사항 인터뷰", "1.1", "지원", 5, "완료"],
                  ["경쟁 서비스 분석", "1.2", "서연", 3, "진행"]]


@pytest.fixture
def g(monkeypatch):
    docs, sheets = FakeDocs(ORIGINAL_DOC), FakeSheets(ORIGINAL_SHEET)
    monkeypatch.setenv("GOOGLE_SHEET_ID", "S")
    monkeypatch.setenv("GOOGLE_DOC_ID", "D")
    monkeypatch.setattr(gsrc, "_docs", lambda: docs)
    monkeypatch.setattr(gsrc, "_sheets", lambda: sheets)
    gsrc.S = gsrc.SourceState()
    state = gsrc.pull_baseline()
    yield docs, sheets, state
    gsrc.S = gsrc.SourceState()


def change(state, ops, cid, who="Ines", text="..."):
    diff = []
    for op in ops:
        diff += apply_op(state, op)
    return {"change_id": cid, "requested_by": who, "reason": f"{who}: {text}", "ops": ops, "diff": diff}


def doc_view(docs):
    return [tuple(p) for p in docs.paras]


# ---------------------------------------------------------------- 테스트

def test_pull_baseline(g):
    _, _, st = g
    board, notes = st.docs["board"], st.docs["notes"]
    assert board.title == "WBS 원본" and board.columns == ["작업", "WBS", "담당", "기간(일)", "상태"]
    assert [r.row_id for r in board.rows] == ["r_g2", "r_g3"] and board.rows[0].cells["기간(일)"] == 5
    assert notes.title == "모바일 주문 앱 v1.0 — 프로젝트 계획"
    assert [s.heading for s in notes.sections] == ["목표", "범위", "리스크", "결정 사항", "액션", "메모"]
    risk = notes.sections[2]
    assert risk.section_id == "s_risk" and risk.binding == "risks"
    assert [i.text for i in risk.items] == ["PG 연동 일정이 계약에 달려 있음"]  # '- ' 떼고, 빈 문단은 항목 아님
    assert gsrc.S.numeric_cols == {"기간(일)"}


def test_sheet_set_cell_then_revert(g):
    _, sheets, st = g
    ch = change(st, [{"op": "set_cell", "doc": "board", "row": "r_g3", "column": "기간(일)", "value": "4"}], "c1")
    gsrc.push_sheet("change.applied", ch)
    cell = sheets.grid[2][3]
    assert cell["v"] == 4 and cell["bg"] and cell["note"].startswith("Ines")  # 숫자 열이라 "4" → 4
    revert_diff(st, ch["diff"])
    gsrc.push_sheet("change.reverted", ch)
    assert sheets.view() == ORIGINAL_SHEET and not sheets.grid[2][3]["bg"] and sheets.grid[2][3]["note"] == ""


def test_sheet_add_delete_rows_and_restore(g):
    _, sheets, st = g
    c1 = change(st, [{"op": "add_row", "doc": "board", "values": {"작업": "결제 테스트", "담당": "Owen"}}], "c1")
    gsrc.push_sheet("change.applied", c1)
    assert sheets.view()[3][:3] == ["결제 테스트", "", "Owen"]
    c2 = change(st, [{"op": "delete_row", "doc": "board", "row": "r_g2"}], "c2")
    gsrc.push_sheet("change.applied", c2)
    assert [r[0] for r in sheets.view()] == ["작업", "경쟁 서비스 분석", "결제 테스트"]
    # 리셋: 역순 되돌리기 + 정리
    for ch in (c2, c1):
        revert_diff(st, ch["diff"])
        gsrc.push_sheet("change.reverted", ch)
    assert sheets.view() == ORIGINAL_SHEET


def reload(sheet=None, doc=None):
    """다른 원본으로 다시 불러온다 → (docs, sheets, state)."""
    docs, sheets = FakeDocs(doc or ORIGINAL_DOC), sheet or FakeSheets(ORIGINAL_SHEET)
    gsrc._docs, gsrc._sheets = lambda: docs, lambda: sheets  # g의 monkeypatch가 끝날 때 원래대로 돌린다
    gsrc.S = gsrc.SourceState()
    return docs, sheets, gsrc.pull_baseline()


BLANKS = [ORIGINAL_SHEET[0], ORIGINAL_SHEET[1], ["", "", "", "", ""], ORIGINAL_SHEET[2],
          ["", "", "", "", ""], ["화면 설계", "2.1", "민지", 4, "예정"]]


def test_blank_rows_do_not_shift_writes(g):
    """시트 중간의 빈 행: 아래 행을 고치면 그 행에 써져야 한다 (예전엔 빈 행 수만큼 위에 썼다)."""
    _, sheets, st = reload(FakeSheets(BLANKS))
    assert [r.row_id for r in st.docs["board"].rows] == ["r_g2", "r_g4", "r_g6"]
    ops = [[{"op": "set_cell", "doc": "board", "row": "r_g6", "column": "상태", "value": "진행"}],
           [{"op": "delete_row", "doc": "board", "row": "r_g4"}],
           [{"op": "add_row", "doc": "board", "values": {"작업": "결제 테스트"}}]]
    done = []
    for n, o in enumerate(ops):
        done.append(change(st, o, f"c{n}"))
        gsrc.push_sheet("change.applied", done[-1])
    assert [r[0] for r in sheets.view()] == ["작업", "요구사항 인터뷰", "", "", "화면 설계", "결제 테스트"]
    assert sheets.view()[4][4] == "진행"
    for ch in reversed(done):
        revert_diff(st, ch["diff"])
        gsrc.push_sheet("change.reverted", ch)
    gsrc.cleanup()
    assert sheets.view() == BLANKS  # 지운 행도 두 빈 행 사이 제자리로


def test_revert_restores_note_color_and_formula(g):
    red = {"rgbColor": {"red": 1.0}}
    src = FakeSheets(ORIGINAL_SHEET)
    src.grid[2][3].update(f="=1+2", note="원래 메모", bg=red)
    src.grid[2][4].update(v="", bg=red)
    _, sheets, st = reload(src)
    before = copy.deepcopy(sheets.grid[2])
    c1 = change(st, [{"op": "set_cell", "doc": "board", "row": "r_g3", "column": "기간(일)", "value": 9}], "c1")
    gsrc.push_sheet("change.applied", c1)
    assert sheets.grid[2][3]["v"] == 9 and sheets.grid[2][3]["note"].endswith("원래 메모")  # 회의 결과를 남겨도 메모는 산다
    c2 = change(st, [{"op": "delete_row", "doc": "board", "row": "r_g3"}], "c2")
    gsrc.push_sheet("change.applied", c2)
    for ch in (c2, c1):
        revert_diff(st, ch["diff"])
        gsrc.push_sheet("change.reverted", ch)
    gsrc.cleanup()
    got = sheets.grid[2]
    assert got[3]["f"] == "=1+2" and got[3]["note"] == "원래 메모" and got[3]["bg"] == red
    assert got[4]["v"] == "" and got[4]["bg"] == red
    assert [c.get("note") or "" for c in got] == [c.get("note") or "" for c in before]


@pytest.mark.parametrize("heading,binding", [
    ("결정사항", "decisions"), ("3. 결정 사항", "decisions"), ("Decisions", "decisions"), ("액션 아이템", "actions"),
    ("✅ 할일", "actions"), ("Action Items:", "actions"), ("주요 리스크", "risks"), ("RISKS", "risks"), ("Notes", "notes"),
    ("결정 전 확인할 것", None), ("목표", None)])
def test_heading_variants(g, heading, binding):
    _, _, st = reload(doc=[("TITLE", "t"), ("HEADING_2", heading), ("NORMAL_TEXT", "- a")])
    assert st.docs["notes"].sections[0].binding == binding


def test_note_without_memo_section(g):
    docs, _, st = g
    c1 = change(st, [{"op": "add_note", "text": "다음 주 휴가"}], "c1")
    gsrc.push_doc("change.applied", c1)
    assert doc_view(docs)[-2:] == [("HEADING_2", "메모"), ("NORMAL_TEXT", "- 다음 주 휴가  · Ines")]
    revert_diff(st, c1["diff"])
    gsrc.push_doc("change.reverted", c1)
    gsrc.cleanup()
    assert doc_view(docs) == ORIGINAL_DOC


def test_line_breaks_and_empty_text_keep_doc_in_step(g):
    """항목 글에 줄바꿈이 있거나 비어도 다음 쓰기가 계속 된다."""
    docs, _, st = g
    done = []
    for n, op in enumerate([{"op": "insert_item", "doc": "notes", "section": "s_risk", "text": "첫 줄\n둘째 줄"},
                            {"op": "update_item", "doc": "notes", "item": "i_g1_1", "text": ""},
                            {"op": "add_section", "doc": "notes", "heading": "새\n섹션"},
                            {"op": "insert_item", "doc": "notes", "section": "s_risk", "text": "다음"}]):
        done.append(change(st, [op], f"c{n}"))
        gsrc.push_doc("change.applied", done[-1])
    texts = [t for _, t in doc_view(docs)]
    assert "- 첫 줄 둘째 줄  · Ines" in texts and "- 다음  · Ines" in texts and "새 섹션" in texts
    for ch in reversed(done):
        revert_diff(st, ch["diff"])
        gsrc.push_doc("change.reverted", ch)
    gsrc.cleanup()
    assert doc_view(docs) == ORIGINAL_DOC


@pytest.mark.parametrize("bad_call", [1, 2, 3])
def test_retry_continues_after_partial_failure(g, monkeypatch, bad_call):
    """문단 3개 중 하나에서 연결이 한 번 끊겨도 재시도가 남은 것만 쓴다 (두 번 쓰지 않고, 막히지도 않는다)."""
    docs, _, st = g
    real, n = docs.batchUpdate, [0]

    def flaky(**kw):
        n[0] += 1
        if n[0] == bad_call:
            raise OSError("SSL")
        return real(**kw)
    monkeypatch.setattr(docs, "batchUpdate", flaky)
    ch = change(st, [{"op": "insert_item", "doc": "notes", "section": "s_risk", "text": t} for t in ("하나", "둘", "셋")], "c1")
    with pytest.raises(OSError):
        gsrc.push_doc("change.applied", ch)
    gsrc.push_doc("change.applied", ch)  # Outbox 재시도
    items = [t for _, t in doc_view(docs) if t.endswith("· Ines")]
    assert items == ["- 하나  · Ines", "- 둘  · Ines", "- 셋  · Ines"]
    gsrc.push_doc("change.applied", change(st, [{"op": "add_note", "text": "그다음"}], "c2"))
    assert doc_view(docs)[-1][1] == "- 그다음  · Ines"


def test_doc_insert_into_existing_section(g):
    docs, _, st = g
    ch = change(st, [{"op": "insert_item", "doc": "notes", "section": "s_risk", "text": "결제 테스트가 불안정함"}], "c1", who="Owen")
    gsrc.push_doc("change.applied", ch)
    v = doc_view(docs)
    i = v.index(("NORMAL_TEXT", "- PG 연동 일정이 계약에 달려 있음"))
    assert v[i + 1] == ("NORMAL_TEXT", "- 결제 테스트가 불안정함  · Owen")  # 기존 마지막 항목 바로 뒤, 같은 머리표
    assert v[-1] == ("NORMAL_TEXT", "")  # 원래 있던 빈 문단은 그대로 끝에


def test_doc_decisions_section_created_then_restored(g):
    docs, _, st = g
    c1 = change(st, [{"op": "add_decision", "text": "출시를 1주 미룬다"}], "c1", who="Ines")
    gsrc.push_doc("change.applied", c1)
    c2 = change(st, [{"op": "add_action", "text": "PG사 계약 확인", "owner": "Ravi"}], "c2", who="Ravi")
    gsrc.push_doc("change.applied", c2)
    c3 = change(st, [{"op": "add_decision", "text": "QA 1명 추가"}], "c3", who="Owen")
    gsrc.push_doc("change.applied", c3)
    v = doc_view(docs)
    assert v[: len(ORIGINAL_DOC)] == ORIGINAL_DOC  # 원본 부분은 그대로
    assert v[len(ORIGINAL_DOC):] == [
        ("HEADING_2", "결정 사항"), ("NORMAL_TEXT", "- 출시를 1주 미룬다  · Ines"), ("NORMAL_TEXT", "- QA 1명 추가  · Owen"),
        ("HEADING_2", "액션"), ("NORMAL_TEXT", "- PG사 계약 확인 — 담당 Ravi  · Ravi"),
    ]
    # 리셋: 역순 되돌리기 → 정리 → 원본과 똑같아야 한다
    for ch in (c3, c2, c1):
        revert_diff(st, ch["diff"])
        gsrc.push_doc("change.reverted", ch)
    gsrc.cleanup()
    assert doc_view(docs) == ORIGINAL_DOC


def test_doc_update_and_delete_middle_item_then_revert(g):
    docs, _, st = g
    c1 = change(st, [{"op": "update_item", "doc": "notes", "item": "i_g2_1", "text": "메뉴 조회·주문"}], "c1")
    gsrc.push_doc("change.applied", c1)
    assert ("NORMAL_TEXT", "- 메뉴 조회·주문  · Ines") in doc_view(docs)
    c2 = change(st, [{"op": "delete_item", "doc": "notes", "item": "i_g2_2"}], "c2")
    gsrc.push_doc("change.applied", c2)
    assert all("소셜 로그인" not in t for _, t in doc_view(docs))
    for ch in (c2, c1):
        revert_diff(st, ch["diff"])
        gsrc.push_doc("change.reverted", ch)
    gsrc.cleanup()
    assert doc_view(docs) == ORIGINAL_DOC


def test_structure_change_is_detected(g):
    docs, _, st = g
    docs.batchUpdate("D", {"requests": [{"insertText": {"location": {"index": 1}, "text": "끼어든 제목\n"}},
                                         {"updateParagraphStyle": {"range": {"startIndex": 1, "endIndex": 2},
                                                                   "paragraphStyle": {"namedStyleType": "HEADING_2"}}}]})
    ch = change(st, [{"op": "insert_item", "doc": "notes", "section": "s_risk", "text": "x"}], "c1")
    before = copy.deepcopy(gsrc.S.sections)
    with pytest.raises(RuntimeError, match="구조"):
        gsrc.push_doc("change.applied", ch)
    assert gsrc.S.sections == before  # 실패하면 모델 그대로 (재시도 가능)


def test_reset_same_room_restores_original(g, tmp_path, monkeypatch):
    """main의 room.reset()은 방 객체를 그대로 쓴다 → 같은 객체로 되돌리기 → 정리 → 원본과 똑같아야 한다."""
    import asyncio

    from server import app as app_mod
    from server import room as room_mod
    from server.sync.outbox import outbox

    docs, sheets, _ = g
    monkeypatch.setenv("EVENT_LOG_DIR", str(tmp_path))

    async def run():
        room = room_mod.Room("main", seed="google")
        monkeypatch.setitem(room_mod.rooms, "main", room)
        room.start()
        outbox.start()
        await room.changes.propose([{"op": "set_cell", "doc": "board", "row": "r_g3", "column": "기간(일)", "value": "4"}],
                                   "Ines", utt_id="u1")
        await room.changes.propose([{"op": "add_decision", "text": "출시를 1주 미룬다"}], "Owen", utt_id="u2")
        await room.changes.propose([{"op": "insert_item", "doc": "notes", "section": "s_risk", "text": "환불 지연"}],
                                   "Owen", utt_id="u3")
        await outbox.queue.join()
        assert sheets.view() != ORIGINAL_SHEET and doc_view(docs) != ORIGINAL_DOC
        same = room
        await app_mod.reset()
        assert room_mod.rooms["main"] is same and not room.changes.changes  # 같은 객체, 새 회의
        await outbox.queue.join()
        return room

    room = asyncio.run(run())
    assert sheets.view() == ORIGINAL_SHEET and not any(c.get("bg") for row in sheets.grid for c in row)
    assert doc_view(docs) == ORIGINAL_DOC
    syncs = [e for e in room.events if e.type.startswith("sync.")]
    assert syncs and all(e.type == "sync.ok" for e in syncs)
    assert all(e.refs.utt_id is None for e in syncs)  # 옛 회의 u1~u3이 새 회의 지연 집계에 섞이지 않는다


def test_shutdown_restores_original(g, tmp_path, monkeypatch):
    """서버 종료(Railway 재배포 SIGTERM) 때 회의 중 변경을 되돌려 원본을 회의 전으로."""
    import asyncio

    from server import app as app_mod
    from server import room as room_mod
    from server.sync.outbox import outbox

    docs, sheets, _ = g
    monkeypatch.setenv("EVENT_LOG_DIR", str(tmp_path))

    async def run():
        room = room_mod.Room("main", seed="google")
        monkeypatch.setitem(room_mod.rooms, "main", room)
        room.start()
        outbox.start()
        await room.changes.propose([{"op": "add_decision", "text": "출시를 1주 미룬다"}], "Owen", utt_id="u1")
        await room.changes.propose([{"op": "set_cell", "doc": "board", "row": "r_g2", "column": "상태", "value": "보류"}],
                                   "Ines", utt_id="u2")
        await outbox.queue.join()
        assert doc_view(docs) != ORIGINAL_DOC and sheets.view() != ORIGINAL_SHEET
        await app_mod.restore_on_shutdown(timeout=5)

    asyncio.run(run())
    assert doc_view(docs) == ORIGINAL_DOC and sheets.view() == ORIGINAL_SHEET


# ---------------------------------------------------------------- 실패·응답 유실·순서를 바꾼 되돌리기

def cells(sheets):
    """값·수식·메모·배경·서식까지 (빈 항목은 빼고) 비교용."""
    # 수식 칸의 v는 가짜 시트가 다시 계산하지 않으니 수식만 본다
    return [[{k: v for k, v in c.items() if (v not in (None, "", {}) or k == "bg" and v is not None) and not (k == "v" and c.get("f"))}
             for c in row] for row in sheets.grid]


def flaky(monkeypatch, api, when, after_write=False):
    """when번째 쓰기들에서 연결이 끊긴다. after_write=True면 Google에는 써졌는데 응답만 못 받은 경우."""
    real, n = api.batchUpdate, [0]

    def call(**kw):
        n[0] += 1
        if n[0] not in when:
            return real(**kw)
        if after_write:
            real(**kw)
        raise OSError("connection lost")
    monkeypatch.setattr(api, "batchUpdate", call)


def outbox_push(push, event_type, ch):
    """Outbox처럼 최대 3번 시도. 성공했으면 True."""
    for _ in range(3):
        try:
            push(event_type, ch)
            return True
        except Exception:
            pass
    return False


ROW_OPS = {"add": {"op": "add_row", "doc": "board", "values": {"작업": "결제 테스트"}},
           "delete": {"op": "delete_row", "doc": "board", "row": "r_g2"}}


@pytest.mark.parametrize("kind", ROW_OPS)
@pytest.mark.parametrize("after_write", [False, True])
def test_sheet_row_retry_writes_once(g, monkeypatch, kind, after_write):
    _, sheets, st = g
    flaky(monkeypatch, sheets, {1}, after_write)
    ch = change(st, [ROW_OPS[kind], {"op": "set_cell", "doc": "board", "row": "r_g3", "column": "상태", "value": "완료"}], "c1")
    assert outbox_push(gsrc.push_sheet, "change.applied", ch)
    want = {"add": ["작업", "요구사항 인터뷰", "경쟁 서비스 분석", "결제 테스트"], "delete": ["작업", "경쟁 서비스 분석"]}[kind]
    assert [r[0] for r in sheets.view()] == want and sheets.view()[want.index("경쟁 서비스 분석")][4] == "완료"
    revert_diff(st, ch["diff"])
    assert outbox_push(gsrc.push_sheet, "change.reverted", ch)
    assert sheets.view() == ORIGINAL_SHEET


@pytest.mark.parametrize("kind", ROW_OPS)
@pytest.mark.parametrize("after_write", [False, True])
def test_sheet_row_gave_up_then_revert(g, monkeypatch, kind, after_write):
    """3번 다 실패해 포기한 변경을 되돌려도(리셋) 행이 겹치거나 막히지 않는다."""
    _, sheets, st = g
    flaky(monkeypatch, sheets, {1, 2, 3} if not after_write else {1}, after_write)
    ch = change(st, [ROW_OPS[kind]], "c1")
    if after_write:  # 써졌는데 응답 유실, 그 뒤 연결이 계속 끊겨 확인도 못 하고 포기
        with monkeypatch.context() as m:
            real = sheets.get
            n = [0]

            def get(*a, **kw):
                n[0] += 1
                if n[0] > 1:
                    raise OSError("offline")
                return real(*a, **kw)
            m.setattr(sheets, "get", get)
            assert not outbox_push(gsrc.push_sheet, "change.applied", ch)
    else:
        assert not outbox_push(gsrc.push_sheet, "change.applied", ch)
    revert_diff(st, ch["diff"])
    assert outbox_push(gsrc.push_sheet, "change.reverted", ch)
    assert sheets.view() == ORIGINAL_SHEET


@pytest.mark.parametrize("op", [
    {"op": "insert_item", "doc": "notes", "section": "s_risk", "text": "하나"}, {"op": "add_decision", "text": "하나"},
    {"op": "delete_item", "doc": "notes", "item": "i_g2_1"}, {"op": "update_item", "doc": "notes", "item": "i_g2_1", "text": "바뀜"},
    {"op": "add_section", "doc": "notes", "heading": "새 섹션"}], ids=lambda o: o["op"])
@pytest.mark.parametrize("event", ["apply", "revert"])
def test_doc_lost_response(g, monkeypatch, op, event):
    docs, _, st = g
    ch = change(st, [op], "c1")
    if event == "apply":
        flaky(monkeypatch, docs, {1}, after_write=True)
        assert outbox_push(gsrc.push_doc, "change.applied", ch)
    else:
        gsrc.push_doc("change.applied", ch)
        flaky(monkeypatch, docs, {1}, after_write=True)
    revert_diff(st, ch["diff"])
    assert outbox_push(gsrc.push_doc, "change.reverted", ch)
    gsrc.cleanup()
    assert doc_view(docs) == ORIGINAL_DOC


@pytest.mark.parametrize("fail", [{1, 2, 3}, {2, 3, 4}, {3, 4, 5}])
def test_doc_gave_up_midway_then_reset(g, monkeypatch, fail):
    """문단 3개를 쓰다 중간에 포기한 뒤 리셋 → 쓴 것만 지워 원본과 똑같이."""
    docs, _, st = g
    ch = change(st, [{"op": "add_decision", "text": t} for t in ("하나", "둘", "셋")], "c1")
    flaky(monkeypatch, docs, fail)
    assert not outbox_push(gsrc.push_doc, "change.applied", ch)
    revert_diff(st, ch["diff"])
    assert outbox_push(gsrc.push_doc, "change.reverted", ch)
    gsrc.cleanup()
    assert doc_view(docs) == ORIGINAL_DOC


def test_cleanup_lost_response(g, monkeypatch):
    docs, sheets, st = g
    c1 = change(st, [{"op": "add_decision", "text": "하나"}], "c1")
    c2 = change(st, [{"op": "set_cell", "doc": "board", "row": "r_g3", "column": "상태", "value": "완료"}], "c2")
    gsrc.push_doc("change.applied", c1)
    gsrc.push_sheet("change.applied", c2)
    revert_diff(st, c1["diff"])
    gsrc.push_doc("change.reverted", c1)
    flaky(monkeypatch, docs, {1}, after_write=True)
    flaky(monkeypatch, sheets, {1})
    assert outbox_push(lambda *_: gsrc.cleanup(), "", {})
    assert doc_view(docs) == ORIGINAL_DOC and sheets.grid[2][4]["bg"] is None  # 남긴 값의 노랑도 지워졌다


@pytest.mark.parametrize("order", ["01", "10"])
@pytest.mark.parametrize("rows", [("r_g5", "r_g4"), ("r_g4", "r_g5"), ("r_g4", "r_g2"), ("r_g2", "r_g7")])
def test_deleted_rows_come_back_in_place_in_any_order(tmp_path, monkeypatch, rows, order):
    """행 두 개를 지우고 어떤 순서로 되돌려도 시트와 화면 모두 제자리. 중간에도 둘의 순서가 같다."""
    import asyncio
    from server import room as room_mod
    grid = [["작업", "상태"], ["T1", "a"], ["", ""], ["T2", "b"], ["T3", "c"], ["", ""], ["T4", "d"]]
    sheets = FakeSheets(grid)
    monkeypatch.setenv("EVENT_LOG_DIR", str(tmp_path))
    monkeypatch.setenv("GOOGLE_SHEET_ID", "S")
    monkeypatch.setenv("GOOGLE_DOC_ID", "D")
    monkeypatch.setattr(gsrc, "_docs", lambda: FakeDocs(ORIGINAL_DOC))
    monkeypatch.setattr(gsrc, "_sheets", lambda: sheets)
    monkeypatch.setattr(gsrc, "S", gsrc.SourceState())
    gsrc.pull_baseline()

    async def run():
        room = room_mod.Room("t", seed="google")

        async def emit(type_, actor, refs, payload):
            if type_ in ("change.applied", "change.reverted"):
                gsrc.push_sheet(type_, copy.deepcopy(payload))
        room.changes.emit = emit
        same = lambda: [r.cells["작업"] for r in room.state.docs["board"].rows] == [r[0] for r in sheets.view()[1:] if r[0]]
        chs = [await room.changes.propose([{"op": "delete_row", "doc": "board", "row": r}], "Ines") for r in rows]
        for k in order:
            assert await room.changes.revert(chs[int(k)].change_id, "Ines") is None
            assert same()
    asyncio.run(run())
    assert sheets.view() == grid


@pytest.mark.parametrize("order", ["012", "021", "102", "120", "201", "210"])
def test_items_deleted_and_inserted_come_back_in_place(tmp_path, monkeypatch, order):
    """문서 항목: 이웃한 둘을 지우고 하나를 넣은 뒤 어떤 순서로 되돌려도 화면과 원본이 같고, 다 되돌리면 원본."""
    import asyncio
    from server import room as room_mod
    doc = [("TITLE", "t"), ("HEADING_2", "목표")] + [("NORMAL_TEXT", f"- {c}") for c in "ABCD"]
    docs = FakeDocs(doc)
    monkeypatch.setenv("EVENT_LOG_DIR", str(tmp_path))
    monkeypatch.setenv("GOOGLE_SHEET_ID", "S")
    monkeypatch.setenv("GOOGLE_DOC_ID", "D")
    monkeypatch.setattr(gsrc, "_docs", lambda: docs)
    monkeypatch.setattr(gsrc, "_sheets", lambda: FakeSheets(ORIGINAL_SHEET))
    monkeypatch.setattr(gsrc, "S", gsrc.SourceState())
    gsrc.pull_baseline()

    async def run():
        room = room_mod.Room("t", seed="google")

        async def emit(type_, actor, refs, payload):
            if type_ in ("change.applied", "change.reverted"):
                gsrc.push_doc(type_, copy.deepcopy(payload))
        room.changes.emit = emit
        same = lambda: [i.text for i in room.state.docs["notes"].sections[0].items] == [
            t[2:].split("  · ")[0] for _, t in doc_view(docs)[2:]]
        chs = [await room.changes.propose([op], "Ines") for op in (
            {"op": "delete_item", "doc": "notes", "item": "i_g1_3"}, {"op": "delete_item", "doc": "notes", "item": "i_g1_2"},
            {"op": "insert_item", "doc": "notes", "section": "s_g1", "text": "새것", "after": "i_g1_1"})]
        assert same()
        for k in order:
            assert await room.changes.revert(chs[int(k)].change_id, "Ines") is None
            assert same()
    asyncio.run(run())
    gsrc.cleanup()
    assert doc_view(docs) == doc


def test_undo_that_gave_up_is_finished_by_the_next_write(g, monkeypatch):
    """되돌리기를 3번 실패해 포기하면 리셋은 그 변경을 다시 보내지 않는다 → 다음 쓰기·정리가 마저 되돌린다."""
    docs, sheets, st = g
    ch = change(st, [{"op": "add_row", "doc": "board", "values": {"작업": "새 행"}}, {"op": "add_decision", "text": "하나"}], "c1")
    gsrc.push_sheet("change.applied", ch)
    gsrc.push_doc("change.applied", ch)
    with monkeypatch.context() as m:
        flaky(m, sheets, {1, 2, 3})
        flaky(m, docs, {1, 2, 3})
        assert not outbox_push(gsrc.push_sheet, "change.reverted", ch) and not outbox_push(gsrc.push_doc, "change.reverted", ch)
    gsrc.cleanup()
    assert sheets.view() == ORIGINAL_SHEET and doc_view(docs) == ORIGINAL_DOC


def test_refused_write_does_not_block_the_next(g, monkeypatch):
    """권한 오류(보호된 칸)처럼 다시 해도 안 되는 쓰기는 버리고 다음 것을 쓴다."""
    _, sheets, st = g

    class Refused(Exception):
        resp = type("R", (), {"status": "403"})
    c1 = change(st, [{"op": "set_cell", "doc": "board", "row": "r_g2", "column": "상태", "value": "보류"}], "c1")
    c2 = change(st, [{"op": "set_cell", "doc": "board", "row": "r_g3", "column": "상태", "value": "완료"}], "c2")
    with monkeypatch.context() as m:
        m.setattr(sheets, "batchUpdate", lambda **k: (_ for _ in ()).throw(Refused()))
        assert not outbox_push(gsrc.push_sheet, "change.applied", c1)
    assert outbox_push(gsrc.push_sheet, "change.applied", c2)
    assert sheets.grid[1][4]["v"] == "완료" == sheets.grid[2][4]["v"] and not sheets.grid[1][4].get("note")


@pytest.mark.parametrize("first", [0, 1])
def test_reset_after_out_of_order_revert(g, first):
    """버튼으로 하나를 먼저 되돌린 뒤 리셋: 리셋은 change의 처음 index로 되돌리지만 원본 순서는 그대로여야 한다."""
    doc = [("TITLE", "t"), ("HEADING_2", "목표")] + [("NORMAL_TEXT", f"- {c}") for c in "ABC"]
    docs, _, st = reload(doc=doc)
    chs = [change(st, [{"op": "delete_item", "doc": "notes", "item": i}], i) for i in ("i_g1_1", "i_g1_2")]
    for ch in chs:
        gsrc.push_doc("change.applied", ch)
    for ch in (chs[first], chs[1 - first]):
        gsrc.push_doc("change.reverted", ch)
    assert doc_view(docs) == doc


def test_first_row_delete_and_revert_keeps_every_format(g):
    """머리글 바로 아래 행: 머리글 서식을 물려받지 않고, 테마 색·검정 배경·날짜 서식·빈 칸까지 그대로."""
    src = FakeSheets(ORIGINAL_SHEET + [["화면", "2", "민지", 1, "예정"]])
    for c in src.grid[0]:
        c.update(bg={"rgbColor": {"blue": 1.0}}, fmt={"textFormat": {"bold": True}})
    src.grid[1][0].update(bg={"themeColor": "ACCENT1"})
    src.grid[1][1].update(bg={"rgbColor": {}}, note="검정")  # 실제 API의 검정
    src.grid[1][3].update(fmt={"numberFormat": {"type": "DATE"}}, f="=TODAY()")
    src.grid[1][4].update(v="")
    before = cells(src)
    _, sheets, st = reload(src)
    ops = [{"op": "set_cell", "doc": "board", "row": "r_g2", "column": c, "value": "x"} for c in ("작업", "WBS")]
    c1 = change(st, ops, "c1")
    gsrc.push_sheet("change.applied", c1)
    c2 = change(st, [{"op": "delete_row", "doc": "board", "row": "r_g2"}], "c2")
    gsrc.push_sheet("change.applied", c2)
    revert_diff(st, c2["diff"])
    gsrc.push_sheet("change.reverted", c2)
    assert sheets.grid[1][0]["v"] == "x" and sheets.grid[1][0]["note"].startswith("Ines")  # 살아 있는 c1의 출처도 함께
    revert_diff(st, c1["diff"])
    gsrc.push_sheet("change.reverted", c1)
    gsrc.cleanup()
    assert cells(sheets) == before


def test_spill_cell_is_emptied_again(g):
    """배열 수식이 채운 칸을 되돌릴 때 값을 써 넣으면 원래 수식이 #REF!가 된다 → 비워 둔다."""
    src = FakeSheets(ORIGINAL_SHEET)
    src.grid[2][3]["spill"] = True
    _, sheets, st = reload(src)
    ch = change(st, [{"op": "set_cell", "doc": "board", "row": "r_g3", "column": "기간(일)", "value": 9}], "c1")
    gsrc.push_sheet("change.applied", ch)
    revert_diff(st, ch["diff"])
    gsrc.push_sheet("change.reverted", ch)
    assert sheets.grid[2][3]["v"] == "" and not sheets.grid[2][3]["f"]


def test_tab_name_with_quote_and_dates(g):
    src = FakeSheets(ORIGINAL_SHEET, title="Team's WBS")
    src.grid[1][3].update(v=46341, shown="2026-11-15")
    _, _, st = reload(src)
    assert st.docs["board"].rows[0].cells["기간(일)"] == "2026-11-15"  # 날짜가 46341로 보이지 않는다


def test_undo_gives_back_the_previous_speaker(g):
    """같은 칸·항목을 둘이 고친 뒤 뒤의 것만 되돌리면 앞사람 출처가 남는다."""
    docs, sheets, st = g
    ops = lambda v: [{"op": "set_cell", "doc": "board", "row": "r_g3", "column": "기간(일)", "value": v},
                     {"op": "update_item", "doc": "notes", "item": "i_g1_1", "text": f"{v}월 출시"}]
    c1, c2 = change(st, ops(7), "c1", who="Ines"), change(st, ops(9), "c2", who="Owen")
    for event, ch in (("change.applied", c1), ("change.applied", c2), ("change.reverted", c2)):
        gsrc.push_sheet(event, ch)
        gsrc.push_doc(event, ch)
    assert sheets.grid[2][3]["v"] == 7 and sheets.grid[2][3]["note"].startswith("Ines")
    assert ("NORMAL_TEXT", "7월 출시  · Ines") in doc_view(docs)
    gsrc.push_sheet("change.reverted", c1)
    gsrc.push_doc("change.reverted", c1)
    assert sheets.view() == ORIGINAL_SHEET and not sheets.grid[2][3]["note"] and doc_view(docs) == ORIGINAL_DOC
