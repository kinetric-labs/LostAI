// 카메라·마이크를 못 연 이유를 사람이 읽는 한 문장으로. author: Mal-Mi-Jal
// (손 인식 훅 useGesture.ts의 cameraReason과 같은 구분. 그 파일은 기능 파트라 따로 둔다)
export function mediaErrorText(e: unknown): string {
  const name = (e as { name?: string })?.name ?? "";
  if (!window.isSecureContext) return "카메라는 localhost나 https 주소에서만 열려요.";
  switch (name) {
    case "NotAllowedError":
    case "SecurityError": return "카메라 권한이 꺼져 있어요. 주소창 왼쪽 아이콘에서 카메라를 허용한 뒤 다시 눌러 주세요.";
    case "NotReadableError":
    case "AbortError": return "다른 앱(Zoom 등)이 카메라를 쓰고 있어요. 그 앱을 닫고 다시 눌러 주세요.";
    case "NotFoundError":
    case "OverconstrainedError": return "카메라를 찾지 못했어요. 연결을 확인하고 다시 눌러 주세요.";
  }
  return `카메라를 열지 못했어요 (${name || String(e)}).`;
}
