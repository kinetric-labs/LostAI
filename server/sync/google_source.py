"""원본 문서 모드 (`SEED=google`). author: Mal-Mi-Jal

팀이 실제로 쓰는 Google Sheet 첫 탭 / Google Doc 첫 탭을 **회의 시작 상태**로 불러오고,
회의 중 바뀐 칸·문단만 **원본에 직접** 고친다. 통째로 덮어쓰지 않는다.

- 불러오기 `pull_baseline()`: 서버 시작 때 1회 (Outbox 시작 전이라 동시 호출 없음)
  - Sheet → doc_key "board": 1행 = 열 이름, 2행부터 행 (row_id `r_g<원래 행 번호>`)
  - Doc → doc_key "notes": TITLE = 문서 제목, HEADING = 섹션, 그 아래 글 있는 문단 = 항목
    ('- ' 머리표는 떼고 기억했다가 쓸 때 다시 붙인다). '리스크' 섹션은 risks 바인딩(s_risk).
    원본에 없는 '결정 사항'·'액션'·'메모'는 로컬에만 빈 섹션으로 두고, 처음 기록될 때 문서 끝에 추가한다.
- 쓰기 `push_sheet()` / `push_doc()`: change의 diff를 순서대로 원본 연산으로 바꾼다.
  - 행·항목 위치는 **Google 쪽 순서 모델**(`layout`, `sections`)로 찾는다. Outbox가 FIFO라 모델과 원본이 같이 움직인다.
  - 쓰다 실패하면 모델을 되돌리고, 응답만 못 받은 것일 수 있으니 다음 쓰기 전에 원본을 읽어 써졌는지 가린다(`_settle_*`).
  - 이번 change 칸·문단은 노란색, 직전 change의 노란색은 지운다. 시트는 셀 메모, 문서는 끝에 회색 '· 누가'.
  - Doc은 문단 위치가 글자 수에 따라 움직이므로 push마다 탭을 조회해 위치를 다시 잡는다.
- 복원 `restore()` (리셋): 회의 중 적용된 change를 역순으로 되돌린 뒤(호출은 Outbox가 함),
  우리가 끝에 추가한 빈 섹션을 지우고 하이라이트를 지운다 → 회의 시작 전 원본으로.

원본 구조를 사람이 회의 중 직접 바꾸면(섹션 추가 등) 위치가 어긋난다 → 검사해서 sync.failed로 알린다.
"""
from __future__ import annotations

import copy
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from server.model.docs import Doc, DocState, Item, Row, Section, Sheet
from server.sync import google_auth

log = logging.getLogger(__name__)

HIGHLIGHT_SHEET = {"red": 1.0, "green": 0.95, "blue": 0.6}
HIGHLIGHT_DOC = {"color": {"rgbColor": {"red": 1.0, "green": 0.95, "blue": 0.6}}}
GRAY = {"color": {"rgbColor": {"red": 0.55, "green": 0.55, "blue": 0.55}}}
BULLET_RE = re.compile(r"^\s*([-•·*]\s+)")
# 섹션 제목 → 바인딩. 제목은 _heading_key로 다듬어(띄어쓰기·번호·기호 뺌, 소문자) 통째로 같을 때만 맞춘다
_HEADINGS = {
    ("s_risk", "risks"): ("리스크", "주요 리스크", "위험", "위험 요소", "리스크 및 대응", "Risk", "Risks", "Key risks"),
    ("s_dec", "decisions"): ("결정 사항", "결정", "주요 결정", "주요 결정 사항", "의사 결정", "Decision", "Decisions", "Key decisions"),
    ("s_act", "actions"): ("액션", "액션 아이템", "할 일", "다음 할 일", "To do", "Action", "Actions", "Action item", "Action items", "Next steps"),
    ("s_memo", "notes"): ("메모", "회의 메모", "기타 메모", "노트", "회의 노트", "Memo", "Note", "Notes", "Meeting notes"),
}
# 원본에 없으면 로컬에 빈 섹션으로 두는 것. 메모가 없으면 add_note가 실패하고 같은 발화의 다른 변경까지 취소된다
EXTRA_SECTIONS = [("s_dec", "결정 사항", "decisions"), ("s_act", "액션", "actions"), ("s_memo", "메모", "notes")]


def _heading_key(heading: str) -> str:
    return re.sub(r"^\d+", "", re.sub(r"[\W_]+", "", heading)).lower()


BINDINGS = {_heading_key(h): sb for sb, hs in _HEADINGS.items() for h in hs}

SHEET_KEY, DOC_KEY = "board", "notes"
BLANK = "_blank"  # 원본 시트의 빈 행 자리 (S.rows 안에서만 쓴다)


class SourceState:
    def __init__(self) -> None:
        self.active = False
        self.sheet_id: str | None = None     # 스프레드시트 ID
        self.sheet_tab: tuple[str, int] | None = None  # (탭 제목, sheetId)
        self.doc_id: str | None = None
        self.doc_tab: str | None = None      # tabId
        self.baseline: DocState | None = None
        # Google 쪽 순서 모델
        self.layout: list[str] = []          # row_id 순서 (헤더 제외). 원본의 빈 행(`_blank<행 번호>`)과 지운 행도 자리를 지킨다
        self.gone: set[str] = set()          # layout 가운데 지금 시트에 없는 행 (되돌리면 layout 자리로 돌아온다)
        self.deleted: dict[str, dict[str, Any]] = {}  # 지운 행 → {cells: 지우기 직전의 줄 통째로, hl: 그때 노랗던 열}
        # 회의 전 칸 (row_id, 열) → {before: 읽은 값, value: userEnteredValue(수식 포함), note, bg}. 되돌릴 때 그대로 돌려놓는다
        self.orig: dict[tuple[str, str], dict[str, Any]] = {}
        self.cols: list[str] = []
        self.numeric_cols: set[str] = set()  # 원본에서 값이 숫자인 열 → "3" 같은 글도 숫자로 쓴다
        self.sections: list[dict[str, Any]] = []  # {section_id, in_google, created, items: [item_id]}
        self.prefix: dict[str, str] = {}     # item_id → '- ' 같은 머리표
        # 노란색인 칸·항목과, 그걸 칠한 (change_id, event_type). 다른 변경이 오면 지운다
        self.hl_cells: set[tuple[str, str]] = set()
        self.hl_items: set[str] = set()
        self.hl_sheet_by: tuple[Any, str] | None = None
        self.hl_doc_by: tuple[Any, str] | None = None
        # 칸 → [(change_id, 메모)], 항목 → [(change_id, 누가)]. 되돌리지 않은 것만, 오래된 것부터
        self.notes: dict[tuple[str, str], list[tuple[Any, str]]] = {}
        self.whos: dict[str, list[tuple[Any, str]]] = {}
        # 쓰다가 응답을 못 받은 것. 다음 쓰기 전에 원본을 읽어 써졌는지 가린다
        self.sheet_pending: tuple[int, int, dict[str, Any]] | None = None  # (쓰기 전 줄 수, 쓴 뒤 줄 수, 쓴 뒤 모델)
        self.doc_pending: dict[str, Any] | None = None                     # 쓴 뒤 모델
        # 아직 다 못 쓴 (event_type, change). 3번 실패해 포기한 것도 남아, 다음 쓰기가 먼저 마무리한다
        self.sheet_todo: list[tuple[str, dict[str, Any]]] = []
        self.doc_todo: list[tuple[str, dict[str, Any]]] = []

    @property
    def rows(self) -> list[str]:
        """지금 시트에 있는 행 순서. 위치 = 색인 + 1 (0번은 헤더)."""
        return [r for r in self.layout if r not in self.gone]


S = SourceState()


def active() -> bool:
    return S.active


# ================================================================ 불러오기

def _sheets():
    return google_auth.service("sheets", "v4").spreadsheets()


def _docs():
    return google_auth.service("docs", "v1").documents()


def _para_text(p: dict[str, Any]) -> str:
    return "".join(r.get("textRun", {}).get("content", "") for r in p.get("elements", [])).rstrip("\n")


def _first_doc_tab(did: str) -> dict[str, Any]:
    d = _docs().get(documentId=did, includeTabsContent=True).execute()
    return d["tabs"][0]


def _doc_paragraphs(tab: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for el in tab["documentTab"]["body"]["content"]:
        p = el.get("paragraph")
        if p is None:
            continue
        out.append({"start": el["startIndex"], "end": el["endIndex"],
                    "style": p.get("paragraphStyle", {}).get("namedStyleType", "NORMAL_TEXT"),
                    "text": _para_text(p)})
    return out


def parse_doc(paras: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """문단 목록 → (문서 제목, [{heading, heading_para, items: [para]}]). 빈 문단은 항목이 아니다."""
    title, sections = "", []
    for p in paras:
        if p["style"] == "TITLE" and not sections:
            title = title or p["text"]
        elif p["style"].startswith("HEADING"):
            sections.append({"heading": p["text"], "heading_para": p, "items": []})
        elif sections and p["text"].strip():
            sections[-1]["items"].append(p)
    return title, sections


def choice_file() -> Path:
    """화면에서 고른 문서 기록 (results/ → gitignore). 문서 ID라 출력·커밋하지 않는다."""
    return Path(os.getenv("EVENT_LOG_DIR", "results")) / "google_source_choice.json"


class SourceError(ValueError):
    """이 문서는 회의 원본으로 못 쓴다 (화면에 그대로 보여 줄 문구)."""


def chosen_ids() -> tuple[str, str]:
    """회의 원본 (sheet, doc) ID. 화면에서 고른 게 있으면 그것, 없으면 .env."""
    try:
        c = json.loads(choice_file().read_text(encoding="utf-8"))
        return c["sheet_id"], c["doc_id"]
    except (OSError, ValueError, KeyError):
        return google_auth.parse_id(os.environ["GOOGLE_SHEET_ID"]), google_auth.parse_id(os.environ["GOOGLE_DOC_ID"])


def save_choice(sheet_id: str, doc_id: str) -> None:
    choice_file().parent.mkdir(parents=True, exist_ok=True)
    choice_file().write_text(json.dumps({"sheet_id": sheet_id, "doc_id": doc_id}), encoding="utf-8")


def clear_choice() -> None:
    """개인 계정 문서를 고르면 지운다: 그 토큰은 메모리에만 있어 다시 켜면 못 연다 → .env 기본 원본으로 시작."""
    choice_file().unlink(missing_ok=True)


def pull_baseline() -> DocState:
    """원본 두 문서를 읽어 회의 시작 상태를 만든다 (서버 시작 때)."""
    global S
    S = load(*chosen_ids())
    return S.baseline.model_copy(deep=True)  # type: ignore[union-attr]


def load(sheet_id: str, doc_id: str) -> SourceState:
    """두 문서를 읽어 새 SourceState를 만든다. 지금 쓰는 S는 건드리지 않는다 (문서 바꾸기: 복원이 끝난 뒤 commit).
    못 쓰는 문서면 SourceError. Outbox 워커 안에서만 부른다 (Google 동시 호출 금지)."""
    global S
    prev, S = S, SourceState()
    try:
        _pull(sheet_id, doc_id)
        return S
    finally:
        S = prev


def commit(st: SourceState) -> None:
    global S
    S = st


def _pull(sheet_id: str, doc_id: str) -> None:
    S.sheet_id, S.doc_id = sheet_id, doc_id
    docs: dict[str, Any] = {}

    meta = _sheets().get(spreadsheetId=S.sheet_id, fields="properties.title,sheets.properties(sheetId,title)").execute()
    tab = meta["sheets"][0]["properties"]
    S.sheet_tab = (tab["title"], tab["sheetId"])
    values = _sheets().values().get(spreadsheetId=S.sheet_id, range=_tab_range(tab["title"]), valueRenderOption="UNFORMATTED_VALUE",
                                    dateTimeRenderOption="FORMATTED_STRING").execute().get("values", [])
    header = [str(h) for h in (values[0] if values else [])]
    if not any(h.strip() for h in header):
        raise SourceError("시트 첫 줄(열 이름)이 비어 있어요. 첫 줄에 '작업, 담당, 상태' 같은 열 이름을 넣어 주세요.")
    if len(set(header)) != len(header) or any(not h.strip() for h in header):
        raise SourceError("시트 첫 줄 열 이름이 비었거나 겹쳐요. 열 이름을 하나씩 다르게 채워 주세요.")
    rows, order = [], []
    for i, line in enumerate(values[1:], start=2):
        if not any(str(v).strip() for v in line):
            order.append(f"{BLANK}{i}")  # 화면에는 안 보이지만 빼면 그 아래 행이 한 칸씩 밀려 써진다
            continue
        order.append(f"r_g{i}")
        rows.append(Row(row_id=f"r_g{i}", cells={c: line[j] for j, c in enumerate(header) if j < len(line) and line[j] != ""}))
    docs[SHEET_KEY] = Sheet(title=meta["properties"]["title"], columns=header, rows=rows)
    S.cols, S.layout = header, order
    S.orig = _original_cells(tab["title"], rows)
    S.numeric_cols = {c for c in header if any(isinstance(r.cells.get(c), (int, float)) and not isinstance(r.cells.get(c), bool) for r in rows)}

    t = _first_doc_tab(S.doc_id)
    if any("table" in el for el in t["documentTab"]["body"]["content"]):
        raise SourceError("문서에 표가 있어요. 표가 있으면 위치 계산이 틀어질 수 있어 회의 원본으로 못 써요.")
    S.doc_tab = t["tabProperties"]["tabId"]
    title, parsed = parse_doc(_doc_paragraphs(t))
    sections, S.sections, S.prefix, used = [], [], {}, set()
    for n, ps in enumerate(parsed, start=1):
        sid, binding = BINDINGS.get(_heading_key(ps["heading"]), (f"s_g{n}", None))
        if sid in used:
            sid, binding = f"s_g{n}", None
        used.add(sid)
        items = []
        for m, p in enumerate(ps["items"], start=1):
            iid = f"i_g{n}_{m}"
            mt = BULLET_RE.match(p["text"])
            S.prefix[iid] = mt.group(1) if mt else ""
            items.append(Item(item_id=iid, text=p["text"][mt.end():] if mt else p["text"]))
        sections.append(Section(section_id=sid, heading=ps["heading"], binding=binding, items=items))
        S.sections.append({"section_id": sid, "in_google": True, "created": False, "items": [i.item_id for i in items]})
    for sid, heading, binding in EXTRA_SECTIONS:
        if sid not in used:
            sections.append(Section(section_id=sid, heading=heading, binding=binding))
            S.sections.append({"section_id": sid, "in_google": False, "created": False, "items": []})
    docs[DOC_KEY] = Doc(title=title or "회의 노트", sections=sections)

    S.baseline = DocState(docs=docs)
    S.active = True
    S.hl_cells, S.hl_items = set(), set()


# ================================================================ 모델 저장·복구

SHEET_MODEL = ("layout", "gone", "hl_cells", "hl_sheet_by", "notes")
DOC_MODEL = ("sections", "prefix", "hl_items", "hl_doc_by", "whos")


def _save(names: tuple[str, ...]) -> dict[str, Any]:
    return {n: copy.deepcopy(getattr(S, n)) for n in names}


def _load_model(saved: dict[str, Any]) -> None:
    for n, v in saved.items():
        setattr(S, n, copy.deepcopy(v))


def _worth_retrying(e: Exception) -> bool:
    """연결 문제나 Google 쪽 일시 오류인가. 권한·잘못된 요청·구조 불일치는 다시 해도 같다."""
    status = getattr(getattr(e, "resp", None), "status", None)
    if status is not None:
        return int(status) in (408, 429) or int(status) >= 500
    return not isinstance(e, (RuntimeError, LookupError, ValueError, TypeError))


def _drain(todo: list[tuple[str, dict[str, Any]]], write: Any, event_type: str | None = None,
           change: dict[str, Any] | None = None) -> None:
    """앞서 포기한 쓰기부터 순서대로 마무리하고 이번 것을 쓴다. 건너뛰면 되돌리기가 빠진 채 리셋이 끝나 원본에 흔적이 남는다."""
    def key(e: str, c: dict[str, Any]) -> tuple[Any, str]:
        return c.get("change_id"), e
    if change is not None and event_type is not None and all(key(*t) != key(event_type, change) for t in todo):
        todo.append((event_type, change))
    while todo:
        e, c = todo[0]
        try:
            write(e, c)
        except Exception as err:
            if _worth_retrying(err):
                raise
            todo.pop(0)
            if change is not None and key(e, c) == key(event_type, change):  # type: ignore[arg-type]
                raise
            log.warning("앞서 실패한 쓰기를 버림 change=%s: %s", c.get("change_id"), err)
        else:
            todo.pop(0)


def _still_live(stack: dict[Any, list[tuple[Any, str]]], key: Any, change: dict[str, Any], reverted: bool, text: str) -> str:
    """칸·항목마다 살아 있는 변경의 출처를 쌓아 둔다. 되돌리면 바로 앞 변경의 출처가 돌아온다 (없으면 "")."""
    cid = change.get("change_id")
    left = [e for e in stack.get(key, []) if e[0] != cid]
    stack[key] = left if reverted else [*left, (cid, text)]
    return stack[key][-1][1] if stack[key] else ""


# ================================================================ 시트

ROW_FIELDS = "userEnteredValue,userEnteredFormat,note,dataValidation,textFormatRuns"


def _tab_range(title: str, cells: str = "") -> str:
    """A1 표기. 탭 이름의 작은따옴표는 두 번 쓴다."""
    return "'" + title.replace("'", "''") + "'" + (f"!{cells}" if cells else "")


def _col_letter(n: int) -> str:
    """1 → A, 27 → AA"""
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def _original_cells(tab_title: str, rows: list[Row]) -> dict[tuple[str, str], dict[str, Any]]:
    """회의 전 칸의 입력값(수식은 수식 그대로)·메모·배경색. 되돌리기가 이걸로 원래 칸을 만든다."""
    area = f"A1:{_col_letter(len(S.cols))}{len(S.layout) + 1}"
    res = _sheets().get(spreadsheetId=S.sheet_id, ranges=[_tab_range(tab_title, area)],
                        fields="sheets(data(rowData(values(userEnteredValue,note,userEnteredFormat(backgroundColorStyle)))))").execute()
    data = ((res["sheets"][0].get("data") or [{}])[0].get("rowData") or [])[1:]
    values = {r.row_id: r.cells for r in rows}
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for n, row_id in enumerate(S.layout):
        line = (data[n].get("values") or []) if n < len(data) else []
        for c, col in enumerate(S.cols):
            cell = line[c] if c < len(line) else {}
            before = values.get(row_id, {}).get(col)
            if cell or before is not None:  # 값은 보이는데 입력값이 없으면 배열 수식이 채운 칸 → 되돌릴 때 비운다
                out[(row_id, col)] = {"before": before, "value": cell.get("userEnteredValue", {}), "note": cell.get("note", ""),
                                      "bg": (cell.get("userEnteredFormat") or {}).get("backgroundColorStyle")}
    return out


def _cell_value(v: Any, col: str | None = None) -> dict[str, Any]:
    if isinstance(v, str) and col in S.numeric_cols and re.fullmatch(r"-?\d+(\.\d+)?", v.strip()):
        v = float(v) if "." in v else int(v)
    if v is None or v == "":
        return {}
    if isinstance(v, bool):
        return {"boolValue": v}
    if isinstance(v, (int, float)):
        return {"numberValue": v}
    return {"stringValue": str(v)}


def _cell_req(row_id: str, col: str, *, value: Any = None, set_value: bool = False,
              note: str | None = None, highlight: bool = False) -> dict[str, Any]:
    """highlight=True면 노랑, False면 회의 전 배경색. note=""면 회의 전 메모, 글이면 그 아래에 회의 전 메모를 남긴다."""
    r, c = S.rows.index(row_id) + 1, S.cols.index(col)
    orig = S.orig.get((row_id, col), {})
    cell: dict[str, Any] = {}
    fields = []
    if set_value:
        # 이 칸을 바꾼 변경이 다 되돌려져 회의 전 값이 됐으면 입력값 그대로 (수식이 계산 결과로 굳지 않게)
        same = bool(orig) and not S.notes.get((row_id, col)) and value == orig["before"]
        cell["userEnteredValue"] = orig["value"] if same else _cell_value(value, col)
        fields.append("userEnteredValue")
    if note is not None:
        cell["note"] = "\n\n".join(t for t in (note, orig.get("note")) if t)
        fields.append("note")
    if not highlight and orig.get("bg") is not None:  # 테마 색도 있고, 검정은 빈 값({})으로 온다
        cell["userEnteredFormat"] = {"backgroundColorStyle": orig["bg"]}
        fields.append("userEnteredFormat.backgroundColorStyle")
    else:
        if highlight:
            cell["userEnteredFormat"] = {"backgroundColor": HIGHLIGHT_SHEET}
        fields.append("userEnteredFormat.backgroundColor")  # 값 없이 필드만 → 기본(채우기 없음)
    return {"updateCells": {"start": {"sheetId": S.sheet_tab[1], "rowIndex": r, "columnIndex": c},
                            "rows": [{"values": [cell]}], "fields": ",".join(fields)}}


def _note(change: dict[str, Any]) -> str:
    who, why = change.get("requested_by") or "?", change.get("reason") or ""
    if why.startswith(f"{who}: "):
        why = why[len(who) + 2:]
    return f"{who} · {why}".strip(" ·")


def _read_row(n: int) -> tuple[int, list[dict[str, Any]]]:
    """(탭의 전체 줄 수, n번째 줄의 칸들). 줄 수는 행 넣기·빼기가 써졌는지 판정하는 데 쓴다."""
    res = _sheets().get(spreadsheetId=S.sheet_id, ranges=[_tab_range(S.sheet_tab[0], f"{n}:{n}")],
                        fields=f"sheets(properties(gridProperties(rowCount)),data(rowData(values({ROW_FIELDS}))))").execute()
    sh = res["sheets"][0]
    line = (sh.get("data") or [{}])[0].get("rowData") or [{}]
    return sh["properties"]["gridProperties"]["rowCount"], line[0].get("values") or []


def _settle_sheet() -> None:
    """응답을 못 받은 행 넣기·빼기가 실제로는 써졌는지 줄 수로 가린다. 모르고 다시 쓰면 행이 겹치거나 옆 행이 지워진다."""
    if S.sheet_pending is None:
        return
    before, after, model = S.sheet_pending
    now, _ = _read_row(1)
    if now == after:
        _load_model(model)
    elif now != before:
        raise RuntimeError("행을 쓰다 연결이 끊긴 사이 원본 시트의 줄 수가 달라짐 → 서버 재시작 필요")
    S.sheet_pending = None


def _write_sheet(reqs: list[dict[str, Any]], rows: tuple[int, int] | None = None) -> None:
    """rows = (쓰기 전, 쓴 뒤) 줄 수. 행을 넣거나 뺄 때만. 칸 쓰기는 두 번 해도 결과가 같다."""
    if not reqs:
        return
    try:
        _sheets().batchUpdate(spreadsheetId=S.sheet_id, body={"requests": reqs}).execute()
    except Exception:
        if rows:
            S.sheet_pending = (*rows, _save(SHEET_MODEL))
        raise


def _insert_row(row_id: str, cells: dict[str, Any], change: dict[str, Any], reverted: bool) -> list[dict[str, Any]]:
    if row_id in S.gone:  # 지운 행 되돌리기: S.layout에 남겨 둔 자리로
        S.gone.discard(row_id)
    else:  # 새 행은 (지운 행까지 쳐서) 마지막 행 아래
        S.layout.insert(max((i for i, r in enumerate(S.layout) if not r.startswith(BLANK)), default=-1) + 1, row_id)
    idx, sheet_id = S.rows.index(row_id), S.sheet_tab[1]
    # 맨 위 행이면 머리글이 아니라 아래 행의 서식을 물려받는다
    reqs: list[dict[str, Any]] = [{"insertDimension": {
        "range": {"sheetId": sheet_id, "dimension": "ROWS", "startIndex": idx + 1, "endIndex": idx + 2},
        "inheritFromBefore": idx > 0 or len(S.rows) == 1}}]
    saved = S.deleted.pop(row_id, None)
    if saved:  # 지우기 직전에 읽어 둔 줄을 통째로. range로 쓰면 saved에 없는 칸은 비워진다
        reqs.append({"updateCells": {"range": {"sheetId": sheet_id, "startRowIndex": idx + 1, "endRowIndex": idx + 2},
                                     "rows": [{"values": saved["cells"]}], "fields": ROW_FIELDS}})
        return reqs + [_cell_req(row_id, col) for col in saved["hl"]]
    near = S.rows[idx - 1] if idx else None
    for col in S.cols:
        if col in cells:
            note = _still_live(S.notes, (row_id, col), change, reverted, _note(change))
            reqs.append(_cell_req(row_id, col, value=cells[col], set_value=True, note=note, highlight=not reverted))
            if not reverted:
                S.hl_cells.add((row_id, col))
        elif (near, col) in S.hl_cells:  # 같은 변경에서 칠한 윗줄의 노랑을 물려받았다
            reqs.append(_cell_req(row_id, col))
    return reqs


def push_sheet(event_type: str, change: dict[str, Any]) -> None:
    _drain(S.sheet_todo, _push_sheet, event_type, change)


def _push_sheet(event_type: str, change: dict[str, Any]) -> None:
    """행 넣기·빼기는 하나씩, 이어진 칸들은 묶어서 쓴다.
    이미 쓴 행인지는 순서 모델이 말해 준다: 재시도나, 쓰다 포기한 변경의 되돌리기는 거기서 이어 간다."""
    _settle_sheet()
    reverted = event_type == "change.reverted"
    diffs = [d for d in change.get("diff") or [] if d["kind"] in ("cell", "row") and d["anchor"].startswith(SHEET_KEY + "/")]
    key = (change.get("change_id"), event_type)
    saved, batch = _save(SHEET_MODEL), []
    try:
        if S.hl_sheet_by != key:  # 직전 변경의 노랑 지우기 (아직 있는 행만)
            batch = _clear_sheet_highlight()
            S.hl_sheet_by = key
        for d in (reversed(diffs) if reverted else diffs):
            parts = d["anchor"].split("/")
            row_id = parts[1]
            after, live = (d["before"] if reverted else d["after"]), row_id in S.rows
            if d["kind"] == "cell":
                col = parts[2]
                if reverted and not live:
                    continue  # 행 추가부터 원본에 못 쓴 경우
                if col not in S.cols or not live:
                    raise RuntimeError(f"원본에 없는 칸: {col}" if live else "이 행은 원본에 쓰지 못해 칸도 쓸 수 없음")
                note = _still_live(S.notes, (row_id, col), change, reverted, _note(change))
                batch.append(_cell_req(row_id, col, value=after, set_value=True, note=note, highlight=not reverted))
                if not reverted:
                    S.hl_cells.add((row_id, col))
                continue
            if live == (after is not None):
                continue  # 이미 넣었거나 뺀 행
            _write_sheet(batch)
            saved, batch = _save(SHEET_MODEL), []
            count, line = _read_row(S.rows.index(row_id) + 2 if live else 1)
            if live:
                idx = S.rows.index(row_id)
                S.deleted[row_id] = {"cells": line, "hl": [c for c in S.cols if (row_id, c) in S.hl_cells]}
                S.gone.add(row_id)
                S.hl_cells = {c for c in S.hl_cells if c[0] != row_id}
                reqs = [{"deleteDimension": {"range": {"sheetId": S.sheet_tab[1], "dimension": "ROWS",
                                                       "startIndex": idx + 1, "endIndex": idx + 2}}}]
            else:
                kept = S.deleted.get(row_id)
                try:
                    reqs = _insert_row(row_id, after.get("cells") or {}, change, reverted)
                    _write_sheet(reqs, (count, count + 1))
                except Exception:
                    if kept:
                        S.deleted[row_id] = kept
                    raise
                saved = _save(SHEET_MODEL)
                continue
            _write_sheet(reqs, (count, count - 1))
            saved = _save(SHEET_MODEL)
        _write_sheet(batch)
    except Exception:
        painted = S.hl_cells
        _load_model(saved)  # 재시도할 수 있게 마지막으로 쓴 데까지 모델을 되돌린다
        S.hl_cells |= painted  # 응답만 못 받았으면 칠해져 있을 수 있다 → 다음에 같이 지운다
        raise


def _clear_sheet_highlight() -> list[dict[str, Any]]:
    live = set(S.rows)
    reqs = [_cell_req(r, c) for r, c in sorted(S.hl_cells) if r in live]
    S.hl_cells = set()
    return reqs


# ================================================================ 문서

def _sec(section_id: str) -> dict[str, Any]:
    for s in S.sections:
        if s["section_id"] == section_id:
            return s
    raise RuntimeError(f"모르는 섹션: {section_id}")


def _locate(paras: list[dict[str, Any]]) -> dict[str, Any]:
    """현재 탭 문단 ↔ 순서 모델 연결. {section_id: {heading_para, items: {item_id: para}}, 'end': 본문 끝}"""
    _, parsed = parse_doc(paras)
    in_google = [s for s in S.sections if s["in_google"]]
    if len(parsed) != len(in_google) or any(len(p["items"]) != len(s["items"]) for p, s in zip(parsed, in_google)):
        raise RuntimeError("원본 Doc 구조가 회의 중 바뀜 (섹션·문단 수 불일치) → 리셋 또는 서버 재시작 필요")
    out: dict[str, Any] = {"end": paras[-1]["end"], "paras": paras}
    for p, s in zip(parsed, in_google):
        out[s["section_id"]] = {"heading_para": p["heading_para"], "items": dict(zip(s["items"], p["items"]))}
    return out


def _item_line(item: dict[str, Any], who: str | None) -> tuple[str, int]:
    """(문단 글, '· 누가'가 시작하는 위치(UTF-16) 또는 -1)."""
    prefix = S.prefix.get(item["item_id"], "- ")
    text = _one_line(item["text"])
    if not (prefix + text).strip():
        text = "(비어 있음)"  # 빈 문단은 항목으로 세지 않아 다음 쓰기부터 개수가 어긋난다
    body = prefix + text + (f" — 담당 {item['meta']['owner']}" if (item.get("meta") or {}).get("owner") else "")
    if not who:
        return body, -1
    return body + f"  · {who}", _u16(body)


def _one_line(text: str) -> str:
    """줄바꿈 → 공백. 항목 하나 = 문단 하나여야 다음 쓰기의 위치 계산이 맞는다 (문단 안 줄바꿈 \\v는 문단을 안 나누므로 둔다)."""
    return re.sub(r"\s*[\r\n\u2028\u2029]+\s*", " ", text)


def _u16(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def _prev_para(p_start: int, loc: dict[str, Any]) -> dict[str, Any]:
    return next(q for q in loc["paras"] if q["end"] == p_start)


def _del_range_to_end(start: int, loc: dict[str, Any]) -> list[dict[str, Any]]:
    """start(문단 시작)부터 탭 끝까지 지운다. 탭의 마지막 줄바꿈은 못 지우므로 앞 문단의 줄바꿈을 대신 지우는데,
    Docs는 문단 서식을 끝 줄바꿈에 붙여 두므로 앞 문단이 지운 문단의 서식을 받아 버린다 → 원래 서식을 다시 준다."""
    prev = _prev_para(start, loc)
    return [{"deleteContentRange": {"range": {"startIndex": start - 1, "endIndex": loc["end"] - 1, "tabId": S.doc_tab}}},
            {"updateParagraphStyle": {"range": {"startIndex": prev["start"], "endIndex": prev["end"], "tabId": S.doc_tab},
                                      "paragraphStyle": {"namedStyleType": prev["style"]}, "fields": "namedStyleType"}}]


def _del_para(p: dict[str, Any], loc: dict[str, Any]) -> list[dict[str, Any]]:
    """문단 하나 지우기 (마지막 문단이면 _del_range_to_end)."""
    if p["end"] >= loc["end"]:
        return _del_range_to_end(p["start"], loc)
    return [{"deleteContentRange": {"range": {"startIndex": p["start"], "endIndex": p["end"], "tabId": S.doc_tab}}}]


def _style_new_paragraph(start: int, text: str, who_at: int, highlight: bool) -> list[dict[str, Any]]:
    end = start + _u16(text)
    rng = {"startIndex": start, "endIndex": end + 1, "tabId": S.doc_tab}
    reqs = [{"updateParagraphStyle": {"range": rng, "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                                      "fields": "namedStyleType"}},
            {"updateTextStyle": {"range": {**rng, "endIndex": end}, "textStyle": {},
                                 "fields": "backgroundColor,foregroundColor,bold,italic"}}]
    if highlight and end > start:
        reqs.append({"updateTextStyle": {"range": {**rng, "endIndex": end}, "textStyle": {"backgroundColor": HIGHLIGHT_DOC},
                                         "fields": "backgroundColor"}})
    if who_at >= 0:
        reqs.append({"updateTextStyle": {"range": {**rng, "startIndex": start + who_at, "endIndex": end},
                                         "textStyle": {"foregroundColor": GRAY}, "fields": "foregroundColor"}})
    return reqs


def _doc_step_needed(d: dict[str, Any], reverted: bool) -> bool:
    """이미 쓴 것(재시도)이거나, 쓰지 못한 것의 되돌리기면 건너뛴다. 무엇을 썼는지는 순서 모델이 말해 준다."""
    parts = d["anchor"].split("/")
    after = d["before"] if reverted else d["after"]
    before = d["after"] if reverted else d["before"]
    sec = next((s for s in S.sections if s["section_id"] == parts[1]), None)
    there = sec is not None if d["kind"] != "item" else sec is not None and parts[2] in sec["items"]
    if before is not None and after is not None:  # 글 바꾸기: 두 번 써도 같다
        return there or not reverted
    if after is not None and d["kind"] == "item" and sec is None:
        return not reverted  # 섹션부터 못 쓴 경우: 새로 쓰는 것이면 _sec가 오류를 낸다
    return there == (after is None)


def _one_doc_diff(loc: dict[str, Any], d: dict[str, Any], reverted: bool, change: dict[str, Any]) -> list[dict[str, Any]]:
    parts = d["anchor"].split("/")
    before, after = (d["after"], d["before"]) if reverted else (d["before"], d["after"])
    if d["kind"] == "heading":
        after = _one_line(after)
    elif d["kind"] == "section" and after:
        after = {**after, "heading": _one_line(after["heading"])}
    tab, reqs = S.doc_tab, []
    if d["kind"] == "item":
        sec = _sec(parts[1])
        iid = parts[2]
        if after is not None:
            who = _still_live(S.whos, iid, change, reverted, change.get("requested_by") or "") or None
            if before is not None and iid not in sec["items"]:
                raise RuntimeError("이 항목은 원본에 쓰지 못해 고칠 수도 없음")
        if before is None:  # 항목 생김
            if not sec["in_google"]:  # 원본에 없는 섹션 → 문서 끝에 제목 추가
                heading = next((h for sid, h, _ in EXTRA_SECTIONS if sid == sec["section_id"]), sec["section_id"])
                at = loc["end"] - 1
                reqs.append({"insertText": {"location": {"index": at, "tabId": tab}, "text": "\n" + heading}})
                h_start = at + 1
                reqs.append({"updateParagraphStyle": {"range": {"startIndex": h_start, "endIndex": h_start + _u16(heading) + 1, "tabId": tab},
                                                      "paragraphStyle": {"namedStyleType": "HEADING_2"}, "fields": "namedStyleType"}})
                reqs.append({"updateTextStyle": {"range": {"startIndex": h_start, "endIndex": h_start + _u16(heading), "tabId": tab},
                                                 "textStyle": {}, "fields": "backgroundColor,foregroundColor"}})
                sec["in_google"], sec["created"] = True, True
                loc[sec["section_id"]] = {"heading_para": {"start": h_start, "end": h_start + _u16(heading) + 1}, "items": {}}
                loc["end"] = h_start + _u16(heading) + 1
                # 섹션 순서 모델: in_google 섹션들 중 맨 끝으로 옮긴다
                S.sections.remove(sec)
                last = max((i for i, s in enumerate(S.sections) if s["in_google"]), default=-1)
                S.sections.insert(last + 1, sec)
            layout = sec.setdefault("layout", list(sec["items"]))  # 지운 항목도 자리를 지킨다 (시트의 S.layout과 같은 규칙)
            if iid in layout:
                above = set(layout[:layout.index(iid)])
                idx = sum(i in above for i in sec["items"])
            else:
                idx = min(d.get("index", len(sec["items"])), len(sec["items"]))
                layout.insert(len(layout) if idx == len(sec["items"]) else layout.index(sec["items"][idx - 1]) + 1 if idx else 0, iid)
            items = loc[sec["section_id"]]["items"]
            if idx < len(sec["items"]):
                at = items[sec["items"][idx]]["start"]
            elif sec["items"]:
                at = items[sec["items"][-1]]["end"]
            else:
                at = loc[sec["section_id"]]["heading_para"]["end"]
            S.prefix.setdefault(iid, next((S.prefix[i] for i in sec["items"] if S.prefix.get(i)), "- "))
            line, who_at = _item_line(after, who)  # 되돌리기면 앞선 변경의 '누가', 없으면 원래 글 그대로
            if at >= loc["end"]:  # 문서 맨 끝: 마지막 줄바꿈 앞에 "\n글"
                reqs.append({"insertText": {"location": {"index": loc["end"] - 1, "tabId": tab}, "text": "\n" + line}})
                start = loc["end"]
            else:
                reqs.append({"insertText": {"location": {"index": at, "tabId": tab}, "text": line + "\n"}})
                start = at
            reqs += _style_new_paragraph(start, line, who_at, highlight=not reverted)
            sec["items"].insert(idx, iid)
            if not reverted:
                S.hl_items.add(iid)
        elif after is None:  # 항목 없어짐
            p = loc[sec["section_id"]]["items"][iid]
            reqs += _del_para(p, loc)
            sec.setdefault("layout", list(sec["items"]))
            sec["items"].remove(iid)
            S.hl_items.discard(iid)
        else:  # 항목 바뀜: 글만 갈아 끼운다 (머리표 포함 한 줄)
            p = loc[sec["section_id"]]["items"][iid]
            line, who_at = _item_line(after, who)
            if p["end"] - 1 > p["start"]:
                reqs.append({"deleteContentRange": {"range": {"startIndex": p["start"], "endIndex": p["end"] - 1, "tabId": tab}}})
            reqs.append({"insertText": {"location": {"index": p["start"], "tabId": tab}, "text": line}})
            reqs += _style_new_paragraph(p["start"], line, who_at, highlight=not reverted)
            if not reverted:
                S.hl_items.add(iid)
    elif d["kind"] == "heading":
        hp = loc[parts[1]]["heading_para"]
        if hp["end"] - 1 > hp["start"]:
            reqs.append({"deleteContentRange": {"range": {"startIndex": hp["start"], "endIndex": hp["end"] - 1, "tabId": tab}}})
        reqs.append({"insertText": {"location": {"index": hp["start"], "tabId": tab}, "text": after}})
    elif d["kind"] == "section":
        sid = parts[1]
        if before is None:  # 섹션 생김 → 끝에 제목
            S.sections.append({"section_id": sid, "in_google": True, "created": True, "items": []})
            at = loc["end"] - 1
            reqs.append({"insertText": {"location": {"index": at, "tabId": tab}, "text": "\n" + after["heading"]}})
            reqs.append({"updateParagraphStyle": {"range": {"startIndex": at + 1, "endIndex": at + 2 + _u16(after["heading"]), "tabId": tab},
                                                  "paragraphStyle": {"namedStyleType": "HEADING_2"}, "fields": "namedStyleType"}})
        else:  # 섹션 없어짐 (항목은 이미 빠져 있다)
            reqs += _del_para(loc[sid]["heading_para"], loc)
            S.sections = [s for s in S.sections if s["section_id"] != sid]
    return reqs


def _clear_highlight_reqs(loc: dict[str, Any]) -> list[dict[str, Any]]:
    reqs = []
    for s in S.sections:
        if not s["in_google"]:
            continue
        for iid, p in loc.get(s["section_id"], {}).get("items", {}).items():
            if iid in S.hl_items and p["end"] - 1 > p["start"]:
                reqs.append({"updateTextStyle": {"range": {"startIndex": p["start"], "endIndex": p["end"] - 1, "tabId": S.doc_tab},
                                                 "textStyle": {}, "fields": "backgroundColor"}})
    S.hl_items = set()
    return reqs


def _settle_doc() -> None:
    """응답을 못 받은 쓰기가 실제로는 써졌는지 섹션·문단 수로 가린다. 글만 바꾼 쓰기는 수가 같지만 다시 써도 결과가 같다."""
    if S.doc_pending is None:
        return
    paras = _doc_paragraphs(_first_doc_tab(S.doc_id))
    try:
        _locate(paras)
    except RuntimeError:
        before = _save(DOC_MODEL)
        _load_model(S.doc_pending)
        try:
            _locate(paras)
        except RuntimeError:
            _load_model(before)
            raise
    S.doc_pending = None


def _doc_write(make: Any) -> None:
    """make(loc) → 요청 목록 (모델도 갱신). 실패하면 모델을 되돌리고, 써졌을 수도 있는 모델은 따로 남긴다."""
    saved, sent = _save(DOC_MODEL), False
    try:
        reqs = make(_locate(_doc_paragraphs(_first_doc_tab(S.doc_id))))  # 앞 쓰기가 위치를 바꿨으니 매번 다시 읽는다
        if reqs:
            sent = True
            _docs().batchUpdate(documentId=S.doc_id, body={"requests": reqs}).execute()
    except Exception:
        after = _save(DOC_MODEL)
        _load_model(saved)
        if sent:
            S.doc_pending = after
            S.hl_items |= after["hl_items"]
        raise


def push_doc(event_type: str, change: dict[str, Any]) -> None:
    _drain(S.doc_todo, _push_doc, event_type, change)


def _push_doc(event_type: str, change: dict[str, Any]) -> None:
    reverted = event_type == "change.reverted"
    diffs = [d for d in change.get("diff") or [] if d["kind"] in ("item", "section", "heading")
             and d["anchor"].startswith(DOC_KEY + "/")]
    if not diffs:
        return
    _settle_doc()
    key = (change.get("change_id"), event_type)

    def step(loc: dict[str, Any], d: dict[str, Any]) -> list[dict[str, Any]]:
        reqs = _clear_highlight_reqs(loc) if S.hl_doc_by != key else []
        S.hl_doc_by = key
        return reqs + _one_doc_diff(loc, d, reverted, change)

    for d in (reversed(diffs) if reverted else diffs):
        if _doc_step_needed(d, reverted):
            _doc_write(lambda loc, d=d: step(loc, d))


# ================================================================ 복원 (리셋)

def cleanup() -> None:
    """change 되돌리기가 끝난 뒤: 하이라이트 지우고, 우리가 추가한 빈 섹션 제목을 지운다."""
    if not S.active:
        return
    _drain(S.sheet_todo, _push_sheet)
    _settle_sheet()
    painted = set(S.hl_cells)
    try:
        _write_sheet(_clear_sheet_highlight())
    except Exception:
        S.hl_cells = painted
        raise
    _drain(S.doc_todo, _push_doc)
    _settle_doc()
    _doc_write(_cleanup_doc)


def _cleanup_doc(loc: dict[str, Any]) -> list[dict[str, Any]]:
    reqs = _clear_highlight_reqs(loc)
    created = [s for s in S.sections if s["created"] and s["in_google"] and not s["items"]]
    if created:
        # 추가한 섹션은 항상 문서 끝에 붙고 항목은 이미 되돌려졌다 → 첫 추가 제목 앞 줄바꿈부터 끝까지 한 번에 지운다
        first = min(loc[s["section_id"]]["heading_para"]["start"] for s in created)
        later = [s for s in S.sections if s["in_google"] and loc[s["section_id"]]["heading_para"]["start"] > first and s not in created]
        if later:
            raise RuntimeError("추가한 섹션 뒤에 다른 섹션이 있음 → 수동 정리 필요")
        reqs += _del_range_to_end(first, loc)
        for s in created:
            s["in_google"], s["created"] = False, False
    return reqs


def baseline_copy() -> DocState:
    assert S.baseline is not None
    return S.baseline.model_copy(deep=True)


def links() -> dict[str, str | None]:
    """원본 탭으로 바로 가는 주소 (Google 호출 없음)."""
    if not S.active:
        return {"sheet": None, "doc": None}
    return {"sheet": f"https://docs.google.com/spreadsheets/d/{S.sheet_id}/edit#gid={S.sheet_tab[1]}",
            "doc": f"https://docs.google.com/document/d/{S.doc_id}/edit?tab={S.doc_tab}"}
