// 회의를 끝내는 말인가. 끝 화면(CLOSED)을 띄운다. 끝을 이야기하기만 하는 말("회의 종료는 3시에", "이 안건 끝나면 회의 종료하죠")은 아니다.
// 낱말이 들어 있는지가 아니라 "마디 하나가 통째로 끝내는 말인지"를 본다. 그래서 시각·조건·다른 회의가 붙으면 저절로 걸러진다.
// 확인: web/scripts/korean_speech_check.ts. author: Mal-Mi-Jal (원래 live.ts의 CLOSE_RE, gitgutgit)

const MEETING = "(?:회의|미팅)\\s*(?:를|을|는|은|도)?";
const HARU = "(?:하죠|하자|하시죠|합시다|합니다|하겠습니다|하겠어요|할게요|할께요|해요|하도록\\s*(?:하겠습니다|하죠|하시죠|할게요|합시다))";
const FINISH = `(?:(?:종료|마무리|끝)\\s*${HARU}|마치(?:죠|자|시죠|겠습니다|겠어요|도록\\s*(?:하겠습니다|하죠|하시죠|할게요|합시다))|마칩(?:시다|니다)|마칠(?:게요|께요)`
  + `|끝내(?:죠|자|시죠|요|겠습니다|도록\\s*(?:하겠습니다|하죠|하시죠|할게요))|끝냅(?:시다|니다)|끝낼(?:게요|께요))`;
const THANKS = "(?:(?:모두\\s*|다들\\s*|정말\\s*)?(?:수고|고생)\\s*(?:들\\s*)?(?:많이\\s*|많으\\s*)?(?:하)?셨(?:습니다|어요)|감사합니다|고맙습니다)";
// 끝내는 말 앞에 와도 뜻이 안 바뀌는 말
const LEAD = `(?:${THANKS}|자|네|예|좋아요|좋습니다|알겠습니다|오케이|그럼|그러면|이제|오늘(?:은|도)?|이번|저희|우리|여러분|이만|그만|여기서|여기까지\\s*하고|여기까지(?:만|로)?|이쯤에서|이쯤|이걸로|이것으로|이상으로`
  + `|슬슬|일단|다들|모두|바로|지금|(?:더|다른|의견|질문|안건|이의|할|하실|말|말씀|\\s)*없으(?:시)?면)`;
const LEADS = `(?:${LEAD}[,\\s]*)*`;
const full = (body: string, flags = "") => new RegExp(`^${body}$`, flags);

/** 회의라는 말이 있으면 긴 말 속의 마디 하나로도 충분하다 */
const CLAUSE = [
  full(`${LEADS}${MEETING}\\s*${LEADS}(?:${FINISH}|종료|마무리|끝(?:입니다|이에요|났습니다)?)`),
  full(`${LEADS}(?:오늘(?:은|도)?|${MEETING})\\s*(?:${MEETING}\\s*)?여기까지(?:만)?\\s*(?:${HARU}|입니다|이에요|예요)?`),
];
/** 회의라는 말이 없으면 한 말 전체가 끝내는 말일 때만 ("로그인은 제가 할게요 마무리하죠"는 로그인 이야기일 수 있다) */
const WHOLE = full(`${LEADS}${FINISH}(?:\\s*${THANKS})*`);

const EN = new RegExp("(?:^|\\s)(?:"
  + "(?:(?:let'?s|let us|we can|we'?ll|i'?ll|we should|please)\\s+)?(?:end|finish|close|adjourn|conclude|wrap up)\\s+(?:the|this|our|today'?s)?\\s*meeting"
  + "|let'?s\\s+(?:wrap|close)\\s+(?:(?:it|this|things)\\s+)?up"
  + "|that'?s a wrap|(?:the |this |our )?meeting(?:'s| is)? (?:over|closed|adjourned)"
  + ")(?:\\s+(?:here|there|now|then|today|for today|for the day))*(?:\\s+(?:thanks|thank you|and|bye)\\b.*)?$", "i");
const EN_NOT = /\b(don'?t|do not|not|never|before|after|when|once|until|till|if|unless|said|says|say|should we|can we|could we|next|last|previous|yesterday|tomorrow|later|at \d+|in \d+)\b/i;

/** 다음 마디가 이러면 남의 말을 옮긴 것이거나 조건이 뒤에 붙은 것이다 ("오늘 여기까지 하죠 하고 끝났어요", "회의 종료하죠 이것만 보면") */
const TAKES_BACK = /^(?:이?라고|하고|고|라는|그랬|했)(?:\s|$)|(?:면|면요|다음에|뒤에|후에|나서)$/;

export function isMeetingEnd(text: string): boolean {
  // 문장부호, 그리고 한국어 받아쓰기에는 부호가 없으므로 말끝(-니다/-요/-죠/-시다, "~ 걸로 하고") 뒤에서도 나눈다. 물음표는 남겨서 질문을 거른다
  const clauses = text.replace(/’/g, "'").replace(/\s+/g, " ")
    .split(/(?<=\?)|[.!~…,\n]+|(?<=(?:니다|시다|[가-힣]요|[가-힣]죠|[걸것]으?로 하고))\s/).map((c) => c.trim()).filter(Boolean);
  if (clauses.some((c, i) => CLAUSE.some((re) => re.test(c)) && !TAKES_BACK.test(clauses[i + 1] ?? ""))) return true;
  if (WHOLE.test(clauses.join(" "))) return true;
  return clauses.some((c) => EN.test(c) && !EN_NOT.test(c));
}
