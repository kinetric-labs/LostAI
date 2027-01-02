// 발화 처리가 실패한 이유(agent.progress stage "failed"의 error)를 사람이 읽는 말로. 원문은 서버 로그와 이벤트에 있다.
// 확인: web/scripts/korean_speech_check.ts. author: Mal-Mi-Jal
export function agentErrorText(error: string): { title: string; next: string } {
  const ai = "AI 연결에 문제가 있어 처리하지 못했어요";
  const code = Number(error.match(/^Error code: (\d{3})/)?.[1] ?? 0); // Anthropic SDK 오류 꼴
  if (code === 401 || code === 403) return { title: ai, next: "서버의 AI 키를 확인해 주세요. 고치기 전에는 다시 말해도 반영되지 않아요." };
  if (/credit balance|usage limit/i.test(error)) return { title: ai, next: "AI 사용 한도를 다 썼어요. 충전하기 전에는 다시 말해도 반영되지 않아요." };
  if (code === 429 || code >= 500) return { title: ai, next: "AI 서버가 붐벼요. 잠시 뒤 다시 말해 주세요." };
  if (/timed? ?out|connection error/i.test(error)) return { title: ai, next: "응답이 오지 않았어요. 다시 말해 주세요." };
  if (code) return { title: ai, next: `다시 말해도 안 되면 서버 로그를 확인해 주세요 (오류 ${code}).` };
  if (/^[가-힣]/.test(error)) return { title: "처리하지 못했어요", next: error }; // 서버가 사람에게 쓴 문장 ("되돌릴 변경이 없어요")
  return { title: "처리하지 못했어요", next: "다시 말해 주세요. 계속 안 되면 서버 로그를 확인해 주세요." };
}

/** 회의에 들어왔을 때 서버의 AI 상태(GET /api/ai-health) 안내. 말해 보기 전에 알린다. 정상, MOCK, 잠깐 붐빔이면 없음. */
export function aiHealthText(ai: unknown): string {
  if (ai === "bad_key") return "AI 키가 만료돼 지금은 말해도 문서가 바뀌지 않아요. 서버의 AI 키를 확인해 주세요.";
  if (ai === "limit") return "AI 사용 한도를 다 써서 지금은 말해도 문서가 바뀌지 않아요.";
  return "";
}
