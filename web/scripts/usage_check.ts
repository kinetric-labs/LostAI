// 이용자 수 세기 확인(lib/usage): 언제 무엇을 보내나, 말이 오간 회의로 보는 때.
// web/ 에서:
//   node_modules/.bin/esbuild scripts/usage_check.ts --bundle --platform=node --format=cjs --outfile=/tmp/u.cjs && node /tmp/u.cjs
// author: ProfessionalSeaweedDevourer
import type { MeetingEvent } from "../src/core/types";
import { talked, tell } from "../src/lib/usage";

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

// ---- 말이 오갔나
const say = (seq: number, speaker: string, text: string, type = "utterance.final") => ({ seq, ts: 0, type, actor: speaker, refs: {}, payload: { speaker, text } }) as MeetingEvent;
const run = (after: number, ...events: MeetingEvent[]) => talked({ events, participants: { Mina: {}, Jun: {} } }, after);
const before = say(2, "Jun", "추정 3으로 바꾸죠");
check("들어오기 전의 말은 세지 않음", run(2, before), false);
check("들어온 뒤의 말", run(2, before, say(3, "Mina", "담당은 저예요")), true);
check("다른 참석자의 말도 회의", run(0, say(1, "Jun", "담당은 저예요")), true);
check("말하는 중인 글은 아직 말이 아님", run(0, say(1, "Mina", "담당은", "utterance.interim")), false);
check("데모 대본의 말은 세지 않음", run(0, say(1, "Haeun", "Let's end the meeting.")), false);

console.log(fail ? `${fail}/${n} FAIL` : `${n}/${n} 통과`);
process.exit(fail ? 1 : 0);
