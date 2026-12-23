// STT 받아쓰기 보정: 한국어 STT는 티켓 키를 소리 나는 대로 적는다 ("PAY-423" → "페이사이삼", "회의 사백이십삼").
// 보드에 실제로 있는 키(셀 값의 ABC-123 꼴)와 숫자가 맞을 때만 키로 바꾼다 → 엉뚱한 말을 바꿀 일이 적다.
// LLM을 거치지 않는 순수 문자열 처리 (말 → 화면 지연에 영향 없음). author: Mal-Mi-Jal
import type { DocState } from "../core/types";

const KEY_RE = /\b([A-Z][A-Z0-9]{1,9})-(\d{1,6})\b/g;
const DIGIT: Record<string, number> = { 공: 0, 영: 0, 일: 1, 이: 2, 삼: 3, 사: 4, 오: 5, 육: 6, 륙: 6, 칠: 7, 팔: 8, 구: 9 };
const UNIT: Record<string, number> = { 십: 10, 백: 100, 천: 1000 };

/** 보드(시트) 셀 값에서 티켓 키 모으기: 숫자 → 키 목록 */
export function ticketKeys(state: DocState | null | undefined): Map<string, string[]> {
  const out = new Map<string, string[]>();
  if (!state) return out;
  for (const d of Object.values(state.docs)) {
    if (d.kind !== "sheet") continue;
    for (const r of d.rows) for (const v of Object.values(r.cells)) {
      if (typeof v !== "string") continue;
      for (const m of v.matchAll(KEY_RE)) {
        const list = out.get(m[2]) ?? [];
        if (!list.includes(m[0])) list.push(m[0]);
        out.set(m[2], list);
      }
    }
  }
  return out;
}

/** "사이삼"(자리마다) 과 "사백이십삼"(자릿값) 두 읽기를 모두 숫자 문자열로. 못 읽으면 빈 배열. */
export function readKoreanNumber(s: string): string[] {
  const t = s.replace(/\s+/g, "");
  if (!t) return [];
  if (/^[0-9]+$/.test(t)) return [t];
  const out: string[] = [];
  if ([...t].every((c) => c in DIGIT || /[0-9]/.test(c))) out.push([...t].map((c) => (c in DIGIT ? DIGIT[c] : c)).join(""));
  if ([...t].some((c) => c in UNIT) && [...t].every((c) => c in DIGIT || c in UNIT)) {
    let total = 0, cur = 0;
    for (const c of t) {
      if (c in DIGIT) cur = DIGIT[c];
      else { total += (cur || 1) * UNIT[c]; cur = 0; }
    }
    out.push(String(total + cur));
  }
  return out;
}

// 숫자 뒤에 붙어도 티켓 번호로 읽을 수 있는 말 (조사, "번"). 이 밖의 말이 붙으면 다른 낱말이다 ("이사님", "423명", "사백이십삼만")
const PARTICLE = "은|는|이|가|을|를|의|도|에|에서|로|으로|랑|이랑|하고|과|와|부터|까지|요|이요|이에요|예요|입니다";
const TAIL_OK = new RegExp(`^(?:번?(?:${PARTICLE})?)$`);
// 숫자 뒤의 단위. 단위 글자로 시작하는 다른 말("423 개발", "423 회의")은 단위가 아니다.
// 띄어 쓴 "건"과 "일"은 뺀다: "사이삼 건은 완료", "사이삼 일은 제가"
const UNIT_WORD = "만|억|천|만\\s?원|원|명|개|개월|시|시간|분|초|월|년|회|퍼센트|프로|달러|유로|엔|주|점|줄|페이지|쪽|배|층|등|위|장|대|곳|살|가지|포인트|킬로|메가|기가|밀리|미터";
const UNIT_END = "(?![가-힣A-Za-z])|(?:이|가|은|는|을|를|도|만|씩|정도|쯤|까지|부터|에|째|간|동안|안에|이에요|예요|입니다|이고|짜리|만큼|이나|이상|이하)";
const AMOUNT = new RegExp(`^\\s*(?:%|(?:${UNIT_WORD})(?:${UNIT_END}))`);
const TICKET_WORD = "티켓|이슈|카드|일감";
const TICKET_AFTER = new RegExp(`^(?:번)?\\s*(?:${TICKET_WORD})`);
const TICKET_BEFORE = new RegExp(`^(?:${TICKET_WORD})$`);

const LETTER: Record<string, string> = { A: "에이", B: "비", C: "씨", D: "디", E: "이", F: "에프", G: "지", H: "에이치", I: "아이", J: "제이", K: "케이", L: "엘", M: "엠",
  N: "엔", O: "오", P: "피", Q: "큐", R: "알", S: "에스", T: "티", U: "유", V: "브이", W: "더블유", X: "엑스", Y: "와이", Z: "제트" };
const PAY_SOUNDS = ["페이", "패이", "폐이", "베이", "배이", "회의", "헤이", "해이"]; // STT가 PAY를 적는 꼴
const INITIALS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
const LETTER_INITIAL: Record<string, string> = { B: "ㅂ", C: "ㅋㅅㅆㅊ", D: "ㄷ", F: "ㅍㅎ", G: "ㄱㅈ", H: "ㅎ", J: "ㅈ", K: "ㅋ", L: "ㄹ", M: "ㅁ", N: "ㄴ", P: "ㅍ", Q: "ㅋ", R: "ㄹ", S: "ㅅㅆ", T: "ㅌ", V: "ㅂ", Z: "ㅈ" };

/** 한글이 그 접두를 읽은 소리인가. sure: 글자 이름대로("유아이" = UI)이거나 PAY의 알려진 꼴. maybe: 첫소리만 맞음 */
function soundsLike(hangul: string, key: string): "sure" | "maybe" | "" {
  const prefix = key.split("-")[0];
  if (!hangul) return "";
  if ([...prefix].map((c) => LETTER[c] ?? c).join("") === hangul || (prefix === "PAY" && PAY_SOUNDS.includes(hangul))) return "sure";
  const initial = INITIALS[Math.floor((hangul.charCodeAt(0) - 0xac00) / 588)];
  return hangul.length <= 3 && !/[은는을를에도로]$/.test(hangul) && (LETTER_INITIAL[prefix[0]] ?? "").includes(initial) ? "maybe" : "";
}

/** 낱말 하나(와 바로 앞 낱말)를 티켓 키로 읽는다. dropPrev: 앞 낱말이 키의 접두였다. 키가 아니면 null */
function readTicket(word: string, prev: string, after: string, keys: Map<string, string[]>): { text: string; dropPrev: boolean } | null {
  const m = word.match(/^([A-Za-z]{2,10}(?=-?[가-힣0-9]))?-?([가-힣0-9]+)([^]*)$/);
  if (!m || (!m[1] && word.startsWith("-")) || /^(?:[A-Za-z]|[.,:~-]\d)/.test(m[3])) return null; // 423ms, 4.23
  const [, attached, body, rest] = m;
  const isNumber = (s: string) => [...s].every((c) => c in DIGIT || c in UNIT || /[0-9]/.test(c));
  const latin = attached ?? (/^[A-Za-z]{2,10}$/.test(prev) ? prev : "");
  for (let p = 0; p <= (latin ? 0 : Math.min(8, body.length - 2)); p++) {
    const pre = body.slice(0, p);
    if (/[0-9]/.test(pre)) break;
    for (let j = body.length; j > p; j--) { // 긴 숫자부터. 뒤 글자는 조사일 수 있다 ("페이사이삼이 급해요")
      const num = body.slice(p, j), tail = body.slice(j);
      const arabic = /^[0-9]+$/.test(num);
      if (!isNumber(num) || (num.length < 2 && !(latin && arabic)) || /^[0-9]/.test(tail)) continue;
      if (AMOUNT.test(tail + rest + after) || !(TAIL_OK.test(tail) || (latin && arabic))) continue;
      for (const val of readKoreanNumber(num)) {
        const all = keys.get(val) ?? [];
        if (latin) { // 다른 라틴 낱말("API 423")이면 건드리지 않는다
          const key = all.find((k) => k.split("-")[0] === latin.toUpperCase());
          if (key) return { text: key + tail + rest, dropPrev: !attached };
          continue;
        }
        if (all.length !== 1) continue;
        const near = p ? pre : /^[가-힣]{1,8}$/.test(prev) ? prev : "";
        const sound = soundsLike(near, all[0]);
        if (p && !sound) continue;
        const ticket = TICKET_BEFORE.test(near) || TICKET_AFTER.test(tail + rest + after);
        // 한두 자리는 흔한 말과 겹친다("할 일이", "우리 사이가") → 접두를 분명히 말했거나 티켓이라고 했을 때만.
        // 아라비아 숫자는 수량일 수 있어 접두나 티켓이라는 말이 있어야 한다. 한글 숫자 세 자리 이상은 그대로 키로 본다
        if (val.length <= 2 ? sound !== "sure" && !ticket : arabic && !sound && !ticket) continue;
        return { text: all[0] + tail + rest, dropPrev: !p && sound === "sure" }; // 첫소리만 맞는 앞 낱말은 사람 이름일 수 있어 남긴다
      }
    }
  }
  return null;
}

/** 받아쓰기 → 키 보정. 보드에 있는 번호이고 그 번호의 키가 하나뿐일 때만 바꾼다. */
export function normalizeTranscript(text: string, keys: Map<string, string[]>): string {
  if (!keys.size) return text;
  const parts = text.split(/(\s+)/); // 짝수 자리 = 낱말, 홀수 자리 = 사이 공백
  const out: string[] = [];
  for (let i = 0; i < parts.length; i += 2) {
    const prev = out.length && out[out.length - 1] === " " ? out[out.length - 2] : "";
    const hit = readTicket(parts[i], prev, parts.slice(i + 1).join(""), keys);
    if (hit?.dropPrev) out.splice(-2);
    out.push(hit?.text ?? parts[i], parts[i + 1] ?? "");
  }
  return out.join("");
}
