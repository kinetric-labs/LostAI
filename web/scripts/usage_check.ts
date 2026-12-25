// 이용자 수 세기 확인(lib/usage): 언제 무엇을 보내나, 회의를 끝낸 것으로 보는 때.
// web/ 에서:
//   node_modules/.bin/esbuild scripts/usage_check.ts --bundle --platform=node --format=cjs --outfile=/tmp/u.cjs && node /tmp/u.cjs
// author: ProfessionalSeaweedDevourer
import type { MeetingEvent } from "../src/core/types";
import { follow, tell, type Stay } from "../src/lib/usage";

let fail = 0, n = 0;
const check = (label: string, got: unknown, want: unknown) => {
  n++;
  if (JSON.stringify(got) !== JSON.stringify(want)) { fail++; console.log(`FAIL ${label}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`); }
};

// ---- 보내기
const sent: string[] = [];
const browser = (origin: string, webdriver = false) => {
  Object.defineProperty(globalThis, "location", { value: { origin }, configurable: true });
  Object.defineProperty(globalThis, "document", { value: { referrer: "https://news.hada.io/" }, configurable: true });
  Object.defineProperty(globalThis, "navigator", { value: { webdriver, sendBeacon: (url: string, body: string) => sent.push(`${url} ${body}`) }, configurable: true });
};
for (const origin of ["http://localhost:5173", "https://lostai-production.up.railway.app", "https://abc.trycloudflare.com", "http://lostai.kinetriclabs.com"]) {
  browser(origin); tell("visit");
}
browser("https://lostai.kinetriclabs.com", true); tell("visit");
check("다른 주소와 자동 조작 브라우저는 보내지 않음", sent, []);
browser("https://lostai.kinetriclabs.com");
tell("visit"); tell("visit"); tell("start");
check("단계마다 한 번만", sent, ["visit", "start"].map((step) => `https://kinetriclabs.com/api/hit {"step":"${step}","ref":"https://news.hada.io/"}`));

// ---- 회의를 따라가기
const say = (seq: number, speaker: string, text: string, type = "utterance.final") => ({ seq, ts: 0, type, actor: speaker, refs: {}, payload: { speaker, text } }) as MeetingEvent;
const run = (...views: MeetingEvent[][]) => {
  let stay: Stay | null = null;
  for (const events of views) stay = follow(stay, { events, participants: { Mina: {}, Jun: {} } });
  return [stay!.spoke, stay!.ended];
};
const before = [say(1, "Jun", "추정 3으로 바꾸죠"), say(2, "Jun", "회의 종료하겠습니다")];
check("들어오기 전의 말은 세지 않음", run(before, before), [false, false]);
check("들어온 뒤의 말", run(before, [...before, say(3, "Mina", "담당은 저예요")]), [true, false]);
check("다른 참석자의 말도 회의", run([], [say(1, "Jun", "담당은 저예요")]), [true, false]);
check("끝내는 말", run([], [say(1, "Mina", "담당은 저예요"), say(2, "Jun", "회의 종료하겠습니다")]), [true, true]);
check("끝난 뒤 다시 말해도 끝까지 간 것", run([], [say(1, "Jun", "회의 종료하겠습니다")], [say(1, "Jun", "회의 종료하겠습니다"), say(2, "Jun", "아 하나만 더요")]), [true, true]);
check("말하는 중인 글은 아직 말이 아님", run([], [say(1, "Mina", "회의 종료하겠습니다", "utterance.interim")]), [false, false]);
check("데모 대본의 말은 세지 않음", run([], [say(1, "Haeun", "Let's end the meeting.")]), [false, false]);
check("새 회의는 번호가 1부터", run([say(9, "Jun", "네")], [say(1, "server", "", "room.reset")], [say(1, "server", "", "room.reset"), say(2, "Mina", "시작하죠")]), [true, false]);

console.log(fail ? `${fail}/${n} FAIL` : `${n}/${n} 통과`);
process.exit(fail ? 1 : 0);
