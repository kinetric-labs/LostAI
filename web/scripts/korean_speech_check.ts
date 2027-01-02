// 한국어 말 처리 확인: 회의 끝 말(lib/meetingEnd), 티켓 번호 보정(capture/normalize), 되돌리기 뒤 화면 상태(core/reducer),
// 마이크 꺼짐 카드와 되돌리기 버튼(views/wall/live).
// web/ 에서:
//   node_modules/.bin/esbuild scripts/korean_speech_check.ts --bundle --platform=node --format=cjs --outfile=/tmp/k.cjs && node /tmp/k.cjs
// author: Mal-Mi-Jal
import { isMeetingEnd } from "../src/lib/meetingEnd";
import { normalizeTranscript, ticketKeys } from "../src/capture/normalize";
import { agentErrorText } from "../src/lib/agentError";
import { initialView, reduceMessage } from "../src/core/reducer";
import { canUndo, liveWall, withHints, withMic } from "../src/views/wall/live";

let fail = 0, n = 0;
const check = (label: string, got: unknown, want: unknown) => { n++; if (got !== want) { fail++; console.log(`FAIL ${label}: got ${got}, want ${want}`); } };

for (const t of ["회의 종료", "회의 종료하겠습니다", "회의를 종료하죠.", "회의를 마치겠습니다", "회의를 여기서 마치겠습니다", "회의 끝!", "그럼 회의 끝냅시다",
  "마무리합시다", "자, 이제 마무리하죠", "오늘은 이만 마치겠습니다", "오늘은 여기까지", "오늘은 여기까지 하죠", "오늘 회의는 여기까지입니다",
  "Let's wrap up", "Okay, that's it for today. Let's end the meeting.", "That's a wrap"]) check(t, isMeetingEnd(t), true);
for (const t of ["회의 종료는 3시에 하죠", "3시에 회의 종료하죠", "회의 끝나고 밥 먹죠", "지난 회의 마무리 못 한 거 있죠?", "다음 회의 마치면 알려주세요", "회의 언제 끝나요?",
  "언제 끝나요?", "아직 안 끝났어요", "회의 종료하기 전에 하나만요", "결제 화면은 마무리합시다", "로그인 작업 끝내죠", "오늘 여기까지 한 일 정리해 주세요",
  "회의 종료하지 말죠", "don't end yet", "Don't end the meeting yet"]) check(t, isMeetingEnd(t), false);

const keys = ticketKeys({ docs: { b: { kind: "sheet", title: "", columns: ["id"], rows: [{ row_id: "r", cells: { id: "PAY-423" } }] } }, conflicts: [], tickets: [], provenance: {} });
for (const [t, want] of [["페이사이삼 추정 3으로 바꾸자", "PAY-423 추정 3으로 바꾸자"], ["페이 423 추정 삼으로", "PAY-423 추정 삼으로"], ["회의사이삼 수정", "PAY-423 수정"],
  ["사이삼번 티켓 완료", "PAY-423번 티켓 완료"], ["예산은 사백이십삼만원이에요", "예산은 사백이십삼만원이에요"], ["사백이십삼 만원", "사백이십삼 만원"], ["참석자는 사백이십삼명", "참석자는 사백이십삼명"]])
  check(t, normalizeTranscript(t, keys), want);

// 말끝 두 묶음: 끝내는 말 / 시각·조건·다른 회의·옮긴 말·질문
for (const list of [["그럼 오늘 여기까지 하고 마치겠습니다", "네 수고하셨습니다 마무리하겠습니다", "오늘 미팅 마무리하겠습니다", "미팅 종료하겠습니다", "그럼 회의를 이쯤에서 마무리하죠", "오늘 회의 여기서 끝"],
  ["이상으로 회의 마치겠습니다", "오늘 회의는 이걸로 마치도록 하겠습니다", "다른 의견 없으시면 회의 종료하겠습니다", "네 좋습니다 그럼 오늘은 여기까지 할게요", "고생 많으셨습니다 회의 끝낼게요", "결제는 그렇게 하죠 회의 종료하겠습니다", "로그인은 민지님이 맡는 걸로 하고 회의 마치겠습니다", "오늘 회의 여기까지 하겠습니다 감사합니다", "자 그럼 끝내죠", "이제 회의 끝내도 될 것 같아요 회의 끝낼게요", "회의를 종료합니다", "미팅 여기서 마칠게요 수고하셨습니다", "okay that's it for today let's end the meeting", "alright let's wrap it up", "thanks everyone let's close the meeting", "The meeting is over", "let's end the meeting thanks everyone", "회의 끝났습니다", "그럼 이만 회의를 마치도록 하죠", "회의종료"]]) for (const t of list) check(t, isMeetingEnd(t), true);
for (const list of [["다섯 시에 회의 종료합시다", "여섯 시까지 회의 마무리합시다", "이 안건 끝나면 회의 종료하죠", "회의 종료하자고 했어요", "팀장님이 회의 종료합니다라고 하면 나가세요", "오늘 여기까지 하죠 하고 끝났어요", "결제 쪽 회의 마무리", "저번주 회의 끝", "Let's wrap it up for the payment screen first"],
  ["오후에 회의 종료하죠", "월요일 회의는 여기까지 했어요", "회의 마치고 자료 보내 주세요", "지금 회의 끝나면 어디로 가요", "디자인 회의 종료했습니다", "회의 끝내면 안 돼요", "회의를 종료할까요", "회의 종료 버튼 만들어 주세요", "회의 종료하죠라는 말 넣어 주세요", "오늘 여기까지 만든 거 보여 주세요", "결제까지 보고 회의 종료하죠", "배포 작업 마무리하겠습니다", "once payment is done let's end the meeting", "let's close the ticket", "she said the meeting is over", "we should end the meeting page with a button", "How do we end the meeting?", "다음 주 회의는 여기까지 하죠", "회의 종료 시간 바꿔 주세요", "끝내주는데요"]]) for (const t of list) check(t, isMeetingEnd(t), false);

// 번호가 짧거나 여러 개인 보드
const many = ticketKeys({ docs: { b: { kind: "sheet", title: "", columns: ["id"], rows: ["PAY-423", "KE-12", "UI-24", "OPS-42", "MAP-317", "PAY-1"].map((id, i) => ({ row_id: `${i}`, cells: { id } })) } }, conflicts: [], tickets: [], provenance: {} });
for (const t of ["참석자는 사백이십삼 명이에요", "작업 12 개 남았어요", "응답 속도가 423ms예요", "일정은 12주 걸려요", "할 일이 많아요", "오늘 이사님 오세요", "우리 사이가 좋아요"])
  check(t, normalizeTranscript(t, many), t); // 번호가 아닌 말은 그대로
for (const [t, want] of [["페이사이삼이 급해요", "PAY-423이 급해요"], ["민지 사이삼 맡아", "민지 PAY-423 맡아"], ["오늘 사이삼 끝냈어요", "오늘 PAY-423 끝냈어요"], ["유아이 이십사 추정 3", "UI-24 추정 3"], ["이십사번 티켓 완료", "UI-24번 티켓 완료"], ["티켓 423 완료", "티켓 PAY-423 완료"], ["pay 423 완료", "PAY-423 완료"], ["PAY사이삼을 완료로", "PAY-423을 완료로"], ["PAY-423 완료", "PAY-423 완료"], ["페이 423 개발 시작", "PAY-423 개발 시작"], ["사이삼 건은 완료", "PAY-423 건은 완료"], ["PAY 일정 바꿔", "PAY 일정 바꿔"], ["API 423 오류", "API 423 오류"], ["423 오류", "423 오류"], ["사용자 423 명", "사용자 423 명"], ["가격은 1,423원", "가격은 1,423원"], ["버전 4.23", "버전 4.23"], ["십이 월에 출시", "십이 월에 출시"], ["민지 317 맡아", "민지 MAP-317 맡아"], ["삼일칠 담당은 한서", "MAP-317 담당은 한서"], ["페이 423, 추정 3", "PAY-423, 추정 3"], ["한서 423 줄 고침", "한서 423 줄 고침"], ["24 시간 안에", "24 시간 안에"], ["오늘 이사이 가요", "오늘 이사이 가요"], ["사백이십삼 페이지 문서", "사백이십삼 페이지 문서"], ["  공백  두 칸  ", "  공백  두 칸  "]])
  check(t, normalizeTranscript(t, many), want);

// 처리 실패 안내: 이유마다 할 일이 다르고, 영어 오류 원문은 화면에 안 나온다
for (const [err, want] of [["Error code: 401 - {'message': 'invalid x-api-key'}", "AI 키"], ["Error code: 400 - Your credit balance is too low", "한도"],
  ["Error code: 529 - overloaded", "붐벼요"], ["Request timed out.", "응답이"], ["Connection error.", "응답이"], ["되돌릴 변경이 없어요", "되돌릴 변경이 없어요"], ["'NoneType' object", "서버 로그"]]) {
  const t = agentErrorText(err);
  check(err, t.next.includes(want) && !/x-api-key|NoneType|overloaded/.test(t.title + t.next), true);
}

// 같은 칸을 두 번 바꾸고 뒤의 것을 되돌리면 앞의 변경이 다시 그 칸의 출처다 (서버 tests/test_revert_order.py와 같은 규칙)
const ch = (id: string, ts: number, before: number, after: number, status: string) => ({ change_id: id, applied_ts: ts, status, targets: ["b/r/n"], approvals: [], diff: [{ kind: "cell", anchor: "b/r/n", before, after }] });
const ev = (type: string, payload: unknown) => ({ kind: "event", event: { seq: 1, ts: 0, type, actor: "a", refs: {}, payload } });
const state = { docs: { b: { kind: "sheet", title: "", columns: ["n"], rows: [{ row_id: "r", cells: { n: 1 } }] } }, conflicts: [], tickets: [], provenance: {} };
let v = reduceMessage(initialView, { kind: "snapshot", room_id: "t", state, changes: [], events: [], participants: {}, paused: false } as any);
for (const m of [ev("change.applied", ch("c1", 1, 1, 2, "applied")), ev("change.applied", ch("c2", 2, 2, 3, "applied")), ev("change.reverted", ch("c2", 2, 2, 3, "reverted"))]) v = reduceMessage(v, m as any);
check("칸 출처", v.state!.provenance["b/r/n"], "c1");
v = reduceMessage(v, ev("change.reverted", ch("c1", 1, 1, 2, "reverted")) as any);
check("모두 되돌리면 출처 없음", v.state!.provenance["b/r/n"], undefined);

// 마이크 꺼짐 카드, 되돌리기 버튼, 같은 안내가 또 왔을 때
{
  const row = (id: string) => ({ row_id: id, cells: { 번호: id, 제목: "일", 담당: "B" } });
  const ch = (id: string, target: string, status = "applied") => ({ change_id: id, utt_id: null, status, requested_by: "Ines", targets: [target], ops: [], approvals: [], applied_ts: 1,
    diff: [{ anchor: target, kind: "cell", before: "A", after: "B" }] });
  const a = "b/r1/담당", z = "b/r2/담당";
  const v: any = { ...initialView, connected: true,
    state: { docs: { b: { kind: "sheet", title: "보드", columns: ["번호", "제목", "담당"], rows: [row("r1"), row("r2")] } }, conflicts: [], tickets: [], provenance: { [a]: "c2", [z]: "c3" } },
    changes: { c1: ch("c1", a), c2: ch("c2", a), c3: ch("c3", z), c4: ch("c4", z, "reverted") } };
  check("뒤에 또 바뀐 칸은 되돌리기 버튼 없음", canUndo(v, v.changes.c1), false);
  check("가장 최근 변경은 되돌리기 버튼 있음", canUndo(v, v.changes.c2), true);
  check("이미 되돌린 변경은 버튼 없음", canUndo(v, v.changes.c4), false);
  const w = liveWall(v);
  check("행마다 버튼 하나씩", w.doc.rows.map((r) => r.src.map((c) => c.undo ?? "-").join()).join("|"), "c2|c3,-");
  check("마이크 켬 = LISTENING", withMic(w, true).cardB.flap, "LISTENING");
  check("켜짐, 꺼짐 모두 같은 카드에 마이크 버튼", [true, false].map((on) => { const m = withMic(w, on).cardB.msg; return m.kind === "mic" && m.on === on; }).join(), "true,true");
  const many = liveWall({ ...v, changes: { ...v.changes, c5: ch("c5", z, "reverted") } }).doc.rows[1].src;
  check("되돌린 표시는 몇 번이든 하나로", many.filter((c) => c.cls === "undo").map((c) => c.t).join(), "2 undone");
  check("마이크 끔 = MIC OFF", `${withMic(w, false).cardB.flap} ${withMic(w, false).now}`, "MIC OFF mic off");
  const paused = withMic(liveWall({ ...v, paused: true }), false);
  check("다른 카드는 마이크가 꺼져도 그대로", paused.cardB.flap, "PAUSED");
  const r2 = (id: string, t: string, o: string) => ({ row_id: id, cells: { 번호: id, 제목: t, 담당: o } });
  const empty: any = { ...v, changes: {}, state: { ...v.state, provenance: {}, docs: { b: { ...v.state.docs.b, rows: [r2("r1", "결제 화면 개편", "지민"), r2("r2", "로그인 오류", "서연")] } } } };
  check("첫 안내는 실제 행과 담당자로", withHints(liveWall(empty), empty, "ko-KR").idle?.join("|"), "이렇게 말해 보세요|“로그인 오류 담당을 지민으로 바꿔 줘”|“다음 회의는 금요일에 하기로 결정했어”");
  check("첫 안내는 인식 언어를 따른다", withHints(liveWall(empty), empty, "en-US").idle?.[1], "“Change the owner of 로그인 오류 to 지민”");
  check("한 번 바뀌면 첫 안내는 사라진다", withHints(w, v, "ko-KR").idle?.join("|"), w.idle?.join("|"));
  const once = reduceMessage(v, { kind: "notice", text: "x" } as any), twice = reduceMessage(once, { kind: "notice", text: "x" } as any);
  check("같은 안내가 또 오면 다시 보인다", twice.noticeSeq !== once.noticeSeq, true);
}

console.log(fail ? `${fail} of ${n} failed` : `ok: ${n} checks`);
process.exit(fail ? 1 : 0);
