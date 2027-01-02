# Note — 태우 (Mal-Mi-Jal) · 서버·UI 메인

> 마지막 업데이트: 2026-12-22
> 한 줄 상태: 🟡 진행 — PR3 남기기/되돌리기 #65 머지 (`8e6ffbd`), Picker 시크릿 창 OK (docs.google.com 추가) · 모두 나가면 새 회의 PR 올림 · 머지 뒤 Railway: 기본 WBS 되돌리기 기본값 + 모두 나감 확인
> 실행: `uv run python -m server.sync.google_auth` · `uv run uvicorn server.app:app --reload --port 8000` · 모드: MOCK

## 현재 목표

- PR #59 머지됨 (11-21 12:42 UTC, merge `70e7bc8`). 로컬 main 받음. #41(TEAM 공지)이 머지될 땐 note 충돌만 풀기
- 배포 확인 (Mal-Mi-Jal, 11-21 밤): '잘 되는 것 같다'. ①②③ 하나하나 봤는지는 따로 안 적음
- 나중 후보 (Mal-Mi-Jal 질문 11-21): 같은 입장 이름 두 사람 막기 — 입장 토큰 = HMAC(이름)뿐(`server/auth/challenge.py:104`)이라 같은 이름이면 서버가 못 가름. 안: /join 때 이미 접속한 이름이면 거절, 또는 토큰에 무작위 값 넣기. 같은 Google 계정 두 탭은 지금도 gsid가 따로라 주인은 고른 탭 하나 → 막지 않음(노트북+폰 같은 사람)
- **▶ #59 머지되면 (배포에서):** ① 탭 2개로 요청 → 주인 카드 → 승인·거절·30초 자동 거절 ② 주인 탭에서 🚪 회의 나가기 → 요청한 탭에 '주인이 회의에 없어요' 확인창 → 예 → 바뀜, 주인 문서는 회의 전으로 (브라우저에서 아직 안 본 것) ③ #58 때 안 본 것: 다른 문서로 바꾼 뒤 새 회의 → 그 문서가 회의 전으로 돌아갔는지
- **▶ #59 배포 확인 뒤: Google 앱 '테스트 → 프로덕션' 게시 (gitgutgit 동의 11-21).** 지금은 테스트 사용자로 등록한 Gmail만 로그인 가능 → 게시하면 누구나 Google 로그인 후 자기 Docs/Sheets를 Picker로 고를 수 있음. 코드 수정 없음 (콘솔 설정만)
  - 왜 #59 뒤: 지금 배포본은 로그인만 하면 주인 허락 없이 문서를 바로 바꿈 → 승인 규칙을 먼저 넣고 문을 연다. **단 11-24~25까지 #59가 안 머지되면 먼저 게시** (서버 토큰 ~11-26 만료가 더 급함)
  - 순서: ① `git switch main` → `git pull` ② 배포 확인 (위 ①②③) ③ GCP 콘솔 → Google 인증 플랫폼 → 대상 → '앱 게시' ④ 등록 안 된 Gmail로 로그인 → Picker로 그 계정 문서 고르기 → 원본으로 열리는지 (#57 때 보류한 '다른 Gmail 확인'도 이걸로) ⑤ 서버 계정 `uv run python -m server.sync.google_auth --relogin` → Railway `GOOGLE_TOKEN_B64` 갱신 (테스트 모드 때 받은 토큰은 7일 만료가 남아 있을 수 있음)
  - 각자 로그인 권한 = `drive.file` + `openid` + email (`server/sync/user_auth.py:26-27`, 민감하지 않은 범위) → Google 심사 없이 게시될 가능성이 높음. '확인되지 않은 앱' 경고가 뜨는지 ④에서 직접 볼 것. 게시할 때 홈페이지·개인정보처리방침 링크를 물어볼 수 있음
  - 서버 계정(`token.json`)은 `spreadsheets`·`documents`(민감 범위)지만 서버 계정 하나만 로그인하므로 심사 없이도 씀
- **▶ 그다음 작업 (PR3 후보): 바꿀 때 옛 문서 '남기기 / 되돌리기' 선택.** 지금은 바꾸면 옛 문서가 무조건 회의 전으로 되돌아감 (`_reset_onto` 2단계 `outbox.enqueue_restore`). Mal-Mi-Jal 질문(11-21) '기존 회의는 저장이 무조건 안 되는 거야?'에서 나옴
  - 안: 남기기 = 되돌리기를 건너뜀 (`enqueue_restore`를 부를지 말지) / 되돌리기 = 지금 동작
  - 누가 고르나 (안): 주인 승인 카드에 [승인 · 내 문서에 남기기] [승인 · 되돌리기] [거절]. 주인이 없을 때(🚪)는 요청한 사람이 확인창에서 고르되 기본값 = 남기기 (남의 문서를 마음대로 되돌리지 않게). 내 문서를 내가 바꿀 때도 고르게. **새 회의(끝 화면)도 고르게, 기본값 = 남기기 (Mal-Mi-Jal 결정 11-21)**. 단 기본 WBS 문서(서버 계정, 팀 시연 문서)는 기본값 = 되돌리기 (Mal-Mi-Jal 결정 11-21, 시연 문서가 회의마다 쌓이지 않게)
  - 엄지 승인은 `server/gestures/` = 77SONNY77 파트라 따로. 버튼만으로 먼저 할 수 있음
  - 시작 전에 `before-you-build`. 지켜볼 점: 남기기면 회의 중 추가한 섹션(결정·액션)도 그대로 남음, 다음 회의에서 그 문서를 다시 고르면 남은 내용이 새 회의 기준(baseline)이 됨
- PR #58 머지됨 (11-21 04:56 UTC, `c321017`). 배포 확인 (Mal-Mi-Jal, 11-21): 회의 끝 → 🆕 새 회의 → 다른 사람 화면도 같이 넘어감, 새 회의에 WBS 기본 문서 뜸. **안 본 것:** 다른 문서로 바꾼 뒤 새 회의 → 그 문서가 회의 전으로 돌아갔는지
- 보류: 다른 Gmail로 남의 문서 접근 확인 (Mal-Mi-Jal 지금 못 함)

## 최근 결과

| 지표                                | 값                                                                                                               | 목표                      | 언제 · 모드                                                    | 결과 파일                                                      |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------- | ------------------------- | -------------------------------------------------------------- | -------------------------------------------------------------- |
| 테스트 (문서 고르기 각자 로그인 뒤) | 110 통과, 19 오류 (`test_server_robustness.py` = Windows에 SIGALRM 없음, 작업 전 기준선 103 통과 + 같은 19 오류) | 전부 통과                 | 11-21 02:30 · MOCK, `.venv`                                    | —                                                              |
| 문서 고르기 실제 (Mal-Mi-Jal 계정)  | 로그인 → Picker로 내 Sheet 불러오기 OK. 바꾸기 시간은 안 잼                                                      | 바꾸기 6초 안팎           | 11-21 · MOCK, localhost:8000                                   | —                                                              |
| 문서 고르기 막힘 확인 (실서버)      | 열쇠 없음·가짜 열쇠 → access 401, 바꾸기 401 / `/api/google/files` 404                                           | 전부 막힘                 | 11-21 02:35 · MOCK                                             | —                                                              |
| 원본 문서 모드 실측                 | 리스크 추가 Doc 859ms · 결정(섹션 생성) 830ms · 행 추가 Sheet 589ms · 취소 507ms, 리셋 후 원본과 **완전히 같음** | —                         | 11-09 11:55 · MOCK, 팀 원본 Sheet/Doc                          | `results/Mal-Mi-Jal_original_backup_1109_1154.json`(원본 백업) |
| 말 → 화면 (대기 포함)               | p50 8.0초 / 최대 12.8초 (n=10)                                                                                   | 2.5초 미만 ❌             | 11-09 11:35 · LIVE haiku-5-5 → sonnet-5-5, 대본 1~2초 간격 2회 | `results/Mal-Mi-Jal_replay_live_1109_1140.json`, `_1145.json`  |
| 순수 처리 (라우터+에디터+적용)      | p50 3.7초 (워밍 후 n=9), 첫 호출 4.9~9.5초                                                                       | 2.5초 미만 ❌ (PoC 3.1초) | 같음                                                           | 같음                                                           |
| 첫 발화 라우터 (워밍업 후)          | 1213ms (워밍업 자체 3086ms, 백그라운드)                                                                          | 콜드 스타트 제거 ✅       | 11-09 11:45 · LIVE haiku-5-5                                   | —                                                              |
| 라우터 / 에디터                     | p50 1.2초 / 2.2초                                                                                                | 0.6초 / 1.5초 ❌          | 같음                                                           | 같음                                                           |
| 처리 대기 (앞 발화 기다림)          | p50 4.9~6.5초                                                                                                    | —                         | 같음                                                           | 같음                                                           |
| 테스트                              | 24/24 통과                                                                                                       | 전부 통과                 | 11-09 11:15 · MOCK                                             | —                                                              |
| 말 → 화면 p50                       | —                                                                                                                | 2.5초 미만                | —                                                              | —                                                              |
| 말 → 화면 (서버)                    | p50 3ms / p95 6ms (n=7)                                                                                          | 2.5초 미만 (LIVE 기준)    | 11-09 11:31 · MOCK                                             | `results/Mal-Mi-Jal_latency_live_google_1109_1135.json`        |
| 말 → Google Doc                     | p50 548ms / p95 607ms (n=5), 호출 자체 544ms                                                                     | —                         | 11-09 11:31 · MOCK, 팀 공용 Doc                                | 같은 파일                                                      |
| 말 → Google Sheet                   | p50 440ms / p95 518ms (n=2)                                                                                      | —                         | 11-09 11:31 · MOCK, 팀 공용 Sheet                              | 같은 파일                                                      |

## 진행 중

- [ ] (Mal-Mi-Jal 요청 12-28) 결정 벽 UX: 마이크 꺼짐 표시, 되돌리기 버튼, 도구 막대 접기 (브랜치 `Mal-Mi-Jal/wall-mic-undo-toolbar`, PR 올림)
  - [x] 실제 크롬 클릭 확인 15개, 대본 6개에서 되돌리기 버튼 안 잘림, `korean_speech_check` 143 (새 8개), `moai_wall_check` 57 (MOCK)
  - [x] (Mal-Mi-Jal 요청) 되돌리기 전에 확인창 `UndoDialog`, 마이크 켜고 끄는 곳은 한 번에 하나만. 질문 화면의 `평상시 화면으로` 버튼이 마이크 버튼을 덮던 것도 옮김. 클릭 확인 26개 (MOCK)
  - [x] (Mal-Mi-Jal 요청) 마이크 켜기 / 끄기를 같은 자리 버튼으로, 'undone by 이름' 칩은 'N undone' 하나로 묶고 자세한 내용은 마우스를 올리면. 클릭 확인 30개, `korean_speech_check` 145 (MOCK)
  - [x] 기본 WBS처럼 열이 많은 문서에서도 ↩가 이름 옆 한 줄에 들어가게 출처 열을 조금 넓힘. PR 올림 (12-28), 비교 사진은 `Mal-Mi-Jal/pr-images` 브랜치
  - [ ] 배포 뒤 기본 WBS 문서에서 되돌리기 → Google 시트까지 확인. AI 키 401 (12-28) → 새 키 기다리는 중

- [ ] (Mal-Mi-Jal 요청 01-02) AI 키 만료 알림: `GET /api/ai-health`(출력 1토큰, 10분 기억) + 회의 화면 안내 + 하루 한 번 확인 `.github/workflows/ai-health.yml`(실패 메일) (브랜치 `Mal-Mi-Jal/ai-health`, PR은 말하면)
  - [x] `tests/test_ai_health.py` 11개, 전체 251 통과 (Windows에서만 실패하는 2개는 그대로), 잘못된 키로 실제 401 → bad_key 확인
  - [ ] 머지 뒤: Actions에서 수동 실행 한 번 (GitHub에서 배포 사이트로 접속되는지, 살아 있는 키로 ok가 나오는지)

- [ ] (팀 요청 11-28) 팀 도메인 `lostai.kinetriclabs.com`으로 옮기기 + 옛 Railway 주소 리다이렉트 (브랜치 Mal-Mi-Jal/custom-domain, 작업 폴더 `D:\Claude\LostAI-domain` = git worktree)
  - [x] 코드: `server/app.py` `redirect_to_canonical_host` — `CANONICAL_HOST`가 있을 때만, `*.up.railway.app` → https 대표 주소 같은 경로·쿼리로 308, 대표 주소의 http(`X-Forwarded-Proto: http`)도 308, `/health` 제외, 그 밖 주소(localhost·터널)는 그대로
  - [x] 시험 `tests/test_canonical_redirect.py` 12개 → 전체 151 통과 + SIGALRM 19 (기준선 같음). 일부러 넣은 버그 4개(/health도 넘김 → 1 실패, 301 → 5 실패, 대표 주소 말고 다 넘김 → 4 실패, 포트·대소문자 안 맞춤 → 1 실패) 다 잡음
  - [x] `server/deploy/RAILWAY.md` 4절: Custom Domain·DNS·Google 설정·변수·확인 순서
  - [ ] 대시보드 (사람): Custom Domain + DNS → Google 원본·리퍼러·승인된 도메인 → 새 주소에서 로그인·Picker 확인 → 머지 뒤 `CANONICAL_HOST` → curl 확인 → README 링크

- [ ] (Google 앱 게시에 필요) 개인정보처리방침 페이지 `web/public/privacy.html` (시작: 11-21 밤, 브랜치 Mal-Mi-Jal/privacy-page, 작업 폴더 `D:\Claude\LostAI-privacy` = git worktree, 커밋 `ebc1d47`, PR gitgutgit/LostAI#60 OPEN 11-21)
  - 왜: GCP 앱 게시에 앱 이름·지원 이메일·홈페이지 URL·개인정보처리방침 URL이 필요. 같은 Railway 도메인에 두면 승인된 도메인 하나로 끝
  - 초안 작성 끝 (코드로 확인한 사실만: 카메라·음성 서버로 안 감, 토큰 메모리에만, 회의 기록 `results/events_*.jsonl` 보관 기간 없음 + 요청 시 삭제, `drive.file`+이메일+OpenID, LIVE면 Anthropic에 발화·이름·문서 일부, Linear는 연결된 경우만, 문의 = GitHub 이슈, Limited Use 문장, 영어 요약)
  - [x] gitgutgit 문구 확인: 그대로 OK ('보관 기간 없음 + 요청 시 삭제' 포함) → 커밋 → push → PR #60 (리뷰어 gitgutgit)
  - [ ] **지금: PR #60 머지 대기**
  - [ ] 머지·배포 뒤 GCP: 홈페이지 `https://lostai-production.up.railway.app/`, 개인정보처리방침 `…/privacy.html`, 승인된 도메인 `lostai-production.up.railway.app` → '대상' → 앱 게시 → 등록 안 된 Gmail로 로그인 확인 → 서버 계정 `--relogin` + Railway `GOOGLE_TOKEN_B64` 갱신 (11-26 전)
  - 순서: 이 PR이 PR3(keep-or-restore)보다 급함 (서버 토큰 만료) → 먼저 머지되게

- [ ] (P1, Mal-Mi-Jal 요청) PR3 옛 문서 '남기기 / 되돌리기' 선택 (시작: 11-21 밤, 브랜치 Mal-Mi-Jal/keep-or-restore)
  - 의도와 검증: 문서를 바꾸거나 새 회의를 열어도 주인이 원하면 회의 결과가 Google 문서에 남게. 기준선 = 무조건 회의 전으로 되돌림, 시험 127 통과 + SIGALRM 19. 문턱 = 남기기·되돌리기·같은 문서 다시 읽기·주인 선택·주인 없음 기본값 시험 전부 + 기존 시험 통과, 일부러 넣은 버그를 잡음, 실제 내 문서로 남기기 → Google에서 확인 → 같은 문서 다시 골라 화면 확인
  - 결정(Mal-Mi-Jal 11-21): 주인 승인 = 주인 카드 [승인·되돌리기][승인·남기기][거절] / 그 밖(내 문서·기본 WBS·주인 없음·새 회의) = 바꾸는 사람이 고름 / 기본값: 기본 WBS = 되돌리기, 각자 문서 = 남기기 / 서버 꺼짐·/api/reset = 되돌리기 그대로
  - [x] 서버: `source_api` `keep_default()`, `SwitchReq.keep`, `AnswerReq.keep`(주인 값이 요청한 사람 값을 덮음), `_reset_onto(keep)` = 되돌리기 건너뛰고 정리(하이라이트·빈 섹션)만, `back_to_default(keep)` 새 결과 `kept`(같은 문서 다시 읽어 새 회의)·`failed_kept`, `GET source`에 `keep_default`. `app.py` `/api/meeting/new {keep}`
  - 찾은 함정: 화면 시작점은 처음 읽을 때 찍어 둔 사본(`baseline_copy`) → 같은 문서에 남기고 새 회의를 열면 화면과 문서가 어긋남 → 남기기면 그 문서를 다시 읽음 (`_reset_onto`를 같은 문서로)
  - [x] 화면: `DocPicker.tsx` 바꾸기 창에 남기기/되돌리기(`KeepChoice`, 기본값 = 서버), 주인 카드 버튼 3개, 주인 없음 확인창 문구. 새 파일 `NewMeetingDialog.tsx` (끝 화면 확인창, confirm 대신), `LiveWallView.tsx`는 몇 줄만
  - [x] 시험: 기존 5개는 바뀐 기본값에 걸림 → 목적(되돌리기 경로)대로 keep=False 명시. 새 시험 8개 → 전체 135 통과 + SIGALRM 19(기준선 같음). 일부러 넣은 버그 3개(같은 문서 남기기인데 다시 안 읽음 → 1개 실패 / 주인 선택 무시 → 2개 / 남기기 무시 → 7개) 다 잡음. tsc·`npm run build` 통과
  - [x] 실제 확인 11-22 (Mal-Mi-Jal 브라우저, MOCK, localhost, SEED=sprint): A 내 문서 남기기 + B 주인 카드 버튼 3개 → '둘 다 되는 것 같다'. 못 본 것: 기본 WBS = 되돌리기 기본값(로컬엔 WBS 없음, 시험으로만) → 머지 뒤 Railway에서. 원래 항목: 내 문서에서 남기기로 바꾸기 → Google에서 결과 남았나 → 같은 문서 다시 골라 화면에 그 내용 / 주인 카드 버튼 3개 / 끝 화면 새 회의 확인창 기본값(WBS = 되돌리기)
  - [x] 커밋·PR (`.env.example` 안내 문구는 루트 파일이라 뺌)
  - 지켜볼 점: 남기면 다음 회의 시작점 = 남은 내용. 되돌리기는 그 회의 변경만 역순으로 빼므로 이전 회의 결과는 남음 (시험으로 확인)

- [ ] (P1, Mal-Mi-Jal 요청) PR2 문서 바꾸기 요청 → 주인 승인 — **PR #59 올림 (11-21 15:20), gitgutgit 확인 대기** (시작: 11-21 오후, 브랜치 Mal-Mi-Jal/switch-approval, 커밋 `e64b663`)
  - 의도와 검증: 문서 주인이 모르는 사이에 회의 문서가 바뀌지 않게. 기준선 = 로그인한 누구나 즉시 바꿈, 주인 확인 0번. 문턱 = 가짜 Google 시험(승인·거절·30초 자동 거절·🚪 나감 → 확인 뒤 바꿈·요청 하나만·주인 아닌 사람/같은 이름 403) 전부 + 기존 시험 통과, 일부러 넣은 버그를 시험이 잡음, 실제 화면 탭 2개 확인
  - 결정(Mal-Mi-Jal 11-21): 기본 WBS(서버 계정)는 처음 바꾸는 사람이 바로 / 그다음은 주인 탭에만 승인·거절, 30초 자동 거절 / 주인 없음 = 🚪 회의 나가기 **또는 30초 넘게 접속 없음**(탭 닫기·끊김이 영영 안 돌아오면 아무도 못 바꾸는 문제 때문) → 요청한 사람 확인창 → 승인 없이 / 요청 하나만 / 결과 알림 / **HTTP만**(계약 안 건드림, 이벤트 로그·리플레이에 안 남음) / 새 회의(끝 화면)는 승인 없이
  - [x] 서버: `room.gone` + `absent_for` (마지막 탭이 닫힌 시각, 🚪 여부 = 닫기 코드 1000), `app.py` ws 닫기 코드 전달. `source_api`: `_pending` 요청 하나, `POST /api/google/source` → 바로 / `pending` / `owner_absent`(+`force`), `POST /api/google/source/answer`(gsid == 주인만), 만료는 물어볼 때마다 확인(타이머 없음), 원본이 바뀌면 요청 취소, 파일 확인·새 문서 만들기는 승인 뒤
  - [x] 화면: `DocPicker.tsx` 로그인한 탭은 2초마다 `/api/google/source` → 주인 = 승인 카드(요청한 사람, 바꿀 문서, 남은 초), 요청한 사람 = 기다림·결과 카드. 남의 문서면 버튼 '주인에게 바꾸기 요청' + 안내. `DocPicker.css` 카드
  - [x] 시험 12개 추가 → 전체 127 통과 + SIGALRM 19 오류(기준선 같음). 기존 'Owen이 Ines 문서 바로 바꿈' 시험은 요청 → 승인으로 고침. 일부러 넣은 버그 3개(승인을 이름으로만 / 만료 확인 빠짐 / 🚪 구분 없음) → 각각 1개 실패로 잡음. tsc·`npm run build` 통과
  - [x] 실제 uvicorn 닫기 코드 (MOCK, 포트 8011): close(1000) → 🚪, 1001(탭 닫기)·연결 끊김 → 🚪 아님
  - [x] 브라우저 확인 (Mal-Mi-Jal, 11-21, MOCK, localhost:8000, SEED=google): 같은 Google 계정 탭 2개(gsid 다름) → 주인 탭에 카드, 승인하면 바뀜, 거절, 30초 자동 거절 OK
  - [ ] 브라우저에서 안 본 것: 주인이 🚪 회의 나가기 한 뒤 요청한 사람 확인창 (시험과 실제 uvicorn 닫기 코드로만 확인)
  - 참고: 이 PC PowerShell에는 `uv`가 PATH에 없음 → `.venv\Scripts\python.exe -m uvicorn server.app:app --port 8000`
  - PR 규칙(gitgutgit): 커밋·PR에 본명 대신 GitHub 아이디, 영어 직역 투(무엇 등) 쓰지 않기
  - 한계: 같은 이름의 다른 사람이 붙어 있으면 주인이 '있음'으로 보임 (입장 토큰이 이름만으로). 주인 화면에 뜨기까지 최대 2초
  - [x] PR #59 올림 (리뷰어 gitgutgit). PR 설명에 확인한 것 / 안 본 것 / 한계 나눠 적음. 본명·직역 투 grep 검사 통과. `.env.example`(내 안내 문구), `.vscode/`는 커밋 안 함
  - [ ] 머지 뒤 배포 확인 (위 '현재 목표' ①②③)
  - 사후 검토: 계획 = 🚪만 '주인 없음', 요청·승인 기록 방법 미정 / 실제 = 🚪 + 30초 넘는 끊김, HTTP만 / 차이 = 탭 닫기는 서버가 🚪와 구분 못 한다고 생각했는데 닫기 코드(1000 vs 1001·1006)로 구분됨, 🚪만 보면 주인이 탭을 닫고 사라질 때 아무도 못 바꿈 / 이유 = 계획 때 ws 닫기 경로(`core/ws.ts leave`, `app.py finally`)를 안 읽음 → 사람 상태를 규칙에 쓸 땐 그 상태가 서버에 어떻게 들어오는지 먼저 확인

- [ ] (Mal-Mi-Jal 요청, gitgutgit 바람) 회의 끝(CLOSED) 화면 '🆕 새 회의 시작' + 새 회의는 항상 기본 원본(WBS PoC 문서)으로 (시작: 11-21 오전, 브랜치 Mal-Mi-Jal/new-meeting-default, 커밋 전)
  - 문제: CLOSED는 화면이 이벤트 로그('회의 종료' 발화)로 판단, '✕ 회의 화면으로'는 내 브라우저에서만 접음 → 새로 들어온 사람도 CLOSED. 화면에서 /api/reset을 부를 길이 사실상 없음 (테스트 대본 드롭다운뿐, 원본 모드에선 숨김). `/api/reset`은 토큰 검사 없음
  - [x] 서버: `POST /api/meeting/new {token}` (입장 토큰 필요) → `source_api.back_to_default()`: SEED=google로 켠 서버면 .env 기본 원본(서버 계정)으로 바꾸며 새 회의 (지금 원본은 지금 주인 토큰으로 복원), 이미 기본/기본 없음/못 엶 → 보통 리셋. 바꾸기 2~4단계는 `_reset_onto` 하나로 (문서 바꾸기와 공유)
  - [x] 화면: `LiveWallView.tsx` 끝 화면에 버튼 + 확인창, `styles.css` `#new-meeting`
  - [x] 시험 5개 추가 (기본으로 복귀·이미 기본·기본 없음·못 엶·토큰 401) → 전체 115 통과 + SIGALRM 19 오류(기준선 같음). 일부러 '옛 주인 토큰 그대로' 버그 → 1개 실패로 잡음. `npm run build` 통과. 로컬 MOCK sprint: 가짜 토큰 401, 진짜 토큰 200 + 이벤트 2 → 1
  - [x] WBS PoC 확인 (읽기만, 11-21): 로컬 `.env`의 GOOGLE_SHEET_ID/DOC_ID와 같은 문서, 주인 = Mal-Mi-Jal(서버 토큰 계정), 편집 권한 둘 다 True, 원본 형식 OK (시트 22행 × 14열, 문서 섹션 목표·범위·마일스톤·리스크 + 빈 결정 사항·액션)
  - PR 규칙(gitgutgit): 커밋·PR에 본명 대신 GitHub 아이디, 영어 직역 투(무엇 등) 쓰지 않기
  - [x] Railway `SEED=google` + WBS PoC ID 넣음 → 배포 `/health` `source: true`, `seed: google` (11-21). 남은 확인: PR #58 머지 뒤 배포에서 바꾸기 → 새 회의 → 기본으로 돌아오는지
  - 주의: 서버 토큰(테스트 모드) ~11-26 만료 → 그 뒤엔 기본 원본 못 열어 sprint/지금 문서로 떨어짐

- [ ] (새 기능, 태우 요청) 문서 고르기를 각자 Google 로그인으로 분리 — PR1 = **#57 올림, 팀장 확인 대기** (시작: 11-21 01:30경, 브랜치 Mal-Mi-Jal/user-google-login, 커밋 `0b5e243`)
  - 의도와 검증: 입장한 사람이 태우 Drive 목록을 보거나 아무 문서나 원본으로 고르지 못하게. 각자 로그인(drive.file) + Google Picker(본인 파일만, 서버 안 거침), 쓰기는 문서 주인 토큰, 한쪽만 고르면 그 사람 Drive에 새 문서. 기준선: 서버 계정 목록 20개가 누구에게나 보임
  - 문턱: 가짜 Google 시험(옛 원본은 옛 주인 토큰으로 복원 / 새 문서는 새 주인 토큰 / 로그인 없으면 거절 / 목록 API 없음) + 기존 시험 통과(기준선 103 통과, Windows SIGALRM 19 오류 제외). 실제: 다른 Gmail로 Picker에 그 계정 파일만, 바꾸기 6초 안팎(MOCK)
  - 결정(태우): PR1 = 로그인+Picker+한쪽 자동 생성 / PR2 = 바꾸기 요청 → 주인 승인 / PR3 = 엄지 승인 + 저장·저장 안 함. `.env.example`은 팀장 확인 전이라 `server/sync/GOOGLE_SETUP.md`에만 적음
  - [x] GCP: 웹 OAuth 클라이언트, Picker API, API 키, 프로젝트 번호, 테스트 사용자 (태우)
  - [x] 서버: `server/sync/user_auth.py`(code → 토큰, 메모리에만), `google_auth.set_owner/as_owner`(쓰기는 주인 토큰), `source_api` config·login·logout·access·바꾸기, 목록 API·`list_files` 삭제, `google_source.clear_choice`
  - [x] 화면: `DocPicker.tsx` Google 로그인(GIS 코드 팝업) + Google Picker(`drive.file`, setAppId), 안 고른 쪽 = 주인이면 그대로 / 아니면 새로
  - [x] 시험: `tests/test_source_switch.py` 사람마다 가짜 Drive(권한 밖 파일 404) 9개 — 전체 107 통과 (SIGALRM 19 오류는 기준선과 같음). 일부러 '주인 토큰 일찍 켜기' 버그 → 5개 실패로 잡음
  - [x] `server/sync/GOOGLE_SETUP.md` 6절 다시 씀 (6-1 GCP 설정)
  - [x] 실제 확인 1 (태우 계정, MOCK, localhost:8000): 로그인 → Picker로 내 Sheet 불러오기 OK. 처음 `invalid_client` = SECRET 칸에 JSON 파일 이름 → `GOOGLE_OAUTH_CLIENT_FILE`(콘솔 JSON 경로) 지원 추가
  - [x] 구멍 막기: 입장 토큰이 이름만으로 만들어져(`challenge.make_token`) 같은 이름이면 내 Google 로그인을 같이 씀 → 로그인마다 무작위 열쇠 gsid(탭 sessionStorage), 요청마다 이름+gsid 확인. 시험: 같은 이름 다른 사람 401, 동시 바꾸기 둘 → 하나만·하나 409. 일부러 '이름만 보는' 버그 → 시험이 잡음. 전체 110 통과
  - [x] PR #57 올림 (11-21 02:37). main과 충돌 없음. #41과는 이 노트 파일만 겹침 (나중에 머지되는 쪽이 풀기)
  - [ ] 다른 Gmail 실제 확인 (태우가 지금 못 함) — 시크릿 창 + 테스트 사용자에 등록된 계정, Picker에 그 계정 파일만 보이는지
  - [x] 11-21 09:29 팀장이 머지 (`0611fce`). Railway 변수 3개(`GOOGLE_OAUTH_CLIENT_JSON`, `GOOGLE_PICKER_API_KEY`, `GOOGLE_PROJECT_NUMBER`) Mal-Mi-Jal이 넣음, 임시 JSON 파일 삭제
  - [x] 배포 확인 (11-21 오전): `/health` OK(dockerfile·web·google_token), Mal-Mi-Jal 계정으로 배포 화면 로그인 OK. 가짜 열쇠 → config·access·바꾸기 401, `/api/google/files` 404. 참고: 배포 `/health`가 `source: false`, seed sprint (예전 계획은 SEED=google)
  - 사후 검토: 계획 = 로그인 + Picker + 한쪽 자동 생성 + 주인 토큰 쓰기 / 실제 = 그대로 + 같은 이름 구멍 막기(gsid) + 콘솔 JSON 파일 읽기 / 차이 = 계획 때 입장 토큰이 이름만으로 만들어진다는 걸 안 봄 / 이유 = 남의 파트 코드(`challenge.make_token`)를 '고유한 토큰'으로 가정함 → 새 권한을 기존 토큰에 묶을 땐 그 토큰이 어떻게 만들어지는지 먼저 읽기
  - `.env.example` 변경은 태우가 써 둔 안내 문구(실제 값 아님, 내 착각) → 루트 파일이라 이번 PR에서 뺌
  - PR1엔 승인·저장 없음: 로그인한 누구나 바로 바꿀 수 있고 옛 주인 문서는 회의 전으로 되돌아감 → PR2·PR3
- [ ] (P0 시연) Railway 배포 — 2시까지 (시작: 13:05, 브랜치 Mal-Mi-Jal/railway)
  - 의도와 검증: 회의 서버 하나를 https로 → 팀원·다른 노트북이 같은 회의·원본 문서·마이크. 문턱: /health OK, 원본 로그, 다른 노트북에서 말 → 원본 반영
  - 결정(태우): Railway만 원본(SEED=google), 내 PC 서버는 sprint로 / LIVE
  - [x] `server/deploy/Dockerfile`(화면 빌드 + 서버, requirements는 uv.lock에서 고정 버전 export), `RAILWAY.md`
  - [x] 서버가 화면(web/dist)도 냄, GOOGLE_TOKEN_JSON 변수 → token.json, 종료 신호 때 원본 복원(restore_on_shutdown, 테스트 추가 50/52)
  - railway.exe는 이 PC 보안 정책이 막음 → 대시보드 + GitHub 연결
  - [ ] 태우: 대시보드 프로젝트·변수·도메인 → 배포 로그 확인
- [ ] (새 기능, 태우 요청) 문서 고르기·새로 만들기 (시작: 12:45, 브랜치 Mal-Mi-Jal/doc-picker)
  - 의도와 검증: `.env`·재시작 없이 화면에서 회의 원본 Sheet/Doc을 고르거나 새로 만든다. 문턱: 바꾸기 5초 안, 옛 원본은 백업과 동일하게 복원, 표 있는 문서·머리 행 없는 시트는 거절하고 회의 그대로. 기준선: .env 수정 + 재시작 (1분+)
  - 결정(태우): Drive 목록 권한 추가 → 재로그인 / Sheet·Doc 따로 고르기 / 입장한 누구나 + 확인창
  - [x] 서버: `server/sync/google_files.py`(목록·만들기), `server/sync/source_api.py`(API 3개), google_source load/commit 분리 + 고른 문서 기록(results/), Outbox `run_exclusive`·`hold`
  - [x] 화면: `components/DocPicker.tsx` (캔버스 헤더). 결정 벽(주현)에는 `<DocPicker />` 한 줄 부탁 예정
  - [x] 테스트: 가짜 Google로 바꾸기→옛 원본 복원→새 원본에 쓰기→되돌아오기, 못 쓰는 문서 거절, 새 문서 틀 (5개). 전체 49/51 (Windows 권한 2개 제외)
  - [x] 태우 재로그인 (Drive 목록 권한 받음)
  - [x] 실제 Google(MOCK): 새로 만들기로 바꾸기 6.0초, 말 → 새 Doc 리스크에 기록, 원본으로 돌아오기 4.2초, 새 Doc은 틀 그대로 복원, 팀 원본 백업과 동일
  - [ ] 목록: GCP 프로젝트에 Google Drive API가 꺼져 있음 (403) → 태우가 콘솔에서 사용 설정 후 재확인
  - 테스트로 만든 '[테스트] 문서 고르기 — 보드 / 회의 노트'가 태우 Drive에 남음 (지우기 권한 없음 → 직접 삭제)
- [ ] (P0) STT 실제 마이크 확인 (시작: 12:05, 브랜치 Mal-Mi-Jal/stt-check)
  - [x] 오류 뒤 재시작 늦추기(0.5→4초, 5번 연속 실패면 멈춤), interim은 바뀔 때만·최대 4번/초 로그에 보냄, 오류 문구 한국어
  - [x] 지연 지표 `stt_interim_to_final` 추가 (첫 interim → final). 테스트 15/15 (SEED=sprint)
  - [x] 1차 실제 확인(MOCK, 11:55 서버): 재시작 OK. 'PAY-423 추정' → '회의사이삼 수정'으로 받아씀. 말 끝 → final 대부분 1초, 가끔 3.5·5초. final 안 와서 한 문장 사라짐
  - [x] 보정: `capture/normalize.ts` 보드에 있는 키와 번호가 맞으면 '페이사이삼'·'사백이십삼' → PAY-423 (node 14케이스)
  - [x] early final: interim이 1.2초 그대로면 먼저 final, 늦은 Chrome final은 중복 안 보냄, 끊길 때 들은 데까지 보냄 (가짜 인식기 6케이스)
  - [x] 지표 `stt_endpoint` (마지막 interim → final). 1차 측정 p50 2.0초 (early final 전)
  - [x] 2차 실제 확인(12:28 서버): **버그** '경쟁 서비스 분석 일주일만 미뤄 줘' → '줘'만 보냄. Chrome이 말하는 중인 문장을 여러 결과 칸으로 쪼개 주는데 early final이 마지막 칸만 봄
  - [x] 고침: Chrome final 전인 칸 전부를 이어 한 덩어리로 처리 (가짜 인식기, Chrome식 쪼갠 결과 7케이스)
  - [ ] 3차 실제 확인 → PR
- [x] (P0) 원본 문서 직접 쓰기 — #11 merge됨 (시작: 11:48, 사용자 결정: 원본 읽기·원본 쓰기 / 리셋=회의 전 복원 / 결정·액션 섹션은 처음 기록 때 끝에 추가)
  - [x] `server/sync/google_source.py` 원본 → DocState (시트1 23행×14열, Tab 1 목표·범위·마일스톤·리스크)
  - [x] Sheets 원본 칸 단위 쓰기 (값·메모·하이라이트, 행 추가·삭제), 기존 칸 서식 보존
  - [x] Docs 원본 문단 단위 쓰기 (삽입·수정·삭제, '· 누가' 회색, 없는 섹션은 끝에 추가)
  - [x] 리셋 = 회의 중 변경 역순 되돌리기 + 추가한 섹션 제거
  - [x] 바로가기 링크를 원본 탭으로
- [ ] (P0) 지연 측정 (시작: 14:30)
  - [x] `server/common/event_latency.py` 이벤트 로그 → 단계별·전체 지연 (CLI 포함)
  - [x] `server/replay.py` 요약 · `/api/stats`에 연결 (mode, vs_goal 포함)
  - [x] MOCK 리플레이 숫자 / 실서버 숫자 (Google 포함)
  - [x] LIVE 리플레이 2회 (사용자 승인)
  - [x] `queue_wait` / `proc_to_applied` 분리
  - [x] Docs 동기화 조회 1회 줄이기 (탭 길이 캐시): 1286ms → 544ms
- [x] (P0) 회의 화면 텍스트 발화 입력창 + STT 상태 표시 — PR #6 merge
  - [x] `web/src/capture/stt.ts` 상태 콜백(듣는 중/권한 거부/미지원/오류), 언어 ko-KR 기본
  - [x] `web/src/views/canvas/CanvasView.tsx` 입력창 (Enter 전송, 연결 끊김 안내) + `core/ws.ts` `send()`가 성공 여부 반환 + `styles.css`
  - [x] typecheck · build 통과 (13:00)
  - [x] 브라우저에서 입력창으로 발화 → 추가 확인 (사용자, 13:10)
- [x] (P0) 화면 상단 Google Sheet/Doc 바로가기 — `/api/links`(입장 토큰 필요, Google 새 호출 없음), `web/src/components/DocLinks.tsx`. Sheet는 보드 탭(gid)으로 열림. Doc은 동기화 구현 전이라 '준비 중'
- [ ] (P0) Google 인증 세팅 (시작: 10:30)
  - [x] PoC OAuth 클라이언트 `credentials.json` 루트로 복사 (PoC `token.json`은 계정 불명이라 안 가져옴)
  - [x] 의존성 추가: google-api-python-client, google-auth-oauthlib, google-auth-httplib2 (`pyproject.toml`, `uv.lock`)
  - [x] `server/sync/google_auth.py` — 로그인·토큰 갱신·서비스 생성·접근 확인 CLI
  - [x] `server/sync/GOOGLE_SETUP.md` — 팀원용 안내
  - [x] `.env` 생성 (`.env.example` 복사, MOCK)
  - [x] 브라우저 로그인 → `token.json` 생성 (10:45)
  - [ ] 팀원 문서 공유받아 접근 확인
  - [ ] 팀원 Gmail 테스트 사용자 등록 여부 확인 (GCP 관리자)

## 할 일

- [ ] (P0) 전체 검토에서 나온 버그 고치기 (12-22, PR 두 개: `Mal-Mi-Jal/source-sync-fixes` = 서버, `Mal-Mi-Jal/wall-speech-fixes` = 화면). MOCK + 가짜 Google + 헤드리스 Chrome으로 확인. **▶ 머지 전에 할 것: Google 문서 사본으로 직접 시험** (첫 행 삭제 → 되돌리기, 날짜·배열 수식 칸, 이름에 `'`가 든 탭, 쓰는 중 인터넷 끊기 → 리셋). 안 본 것: 실제 마이크·카메라, LIVE
  - [x] `server/sync/google_source.py`: 시트 중간에 빈 행이 있으면 엉뚱한 행에 씀 / 문단 여러 개 쓰다 한 번 실패하거나 글에 줄바꿈이 있으면 그 뒤 Doc 동기화가 계속 실패 / '메모' 섹션이 없으면 `add_note` 실패 / 되돌려도 원래 셀 메모·배경색이 사라짐
  - [x] `web/src/views/wall/LiveWallView.tsx`: 기본 화면 마이크에 `normalizeTranscript`·상태 표시가 안 붙음, 연결이 끊겨도 표시 없음 (`connected`가 false로 안 돌아감)
  - [x] `web/src/views/join/JoinView.tsx`: 카메라 거부 때 안내 없음
  - [x] `web/src/lib/meetingEnd.ts`: '마무리합시다'를 못 알아듣고 '회의 끝나고 밥 먹죠'에 끝 화면이 뜸 (#44 화면 쪽) · `server/room.py`: 긴 회의에서 새로고침하면 앞 회의록이 사라짐
  - [ ] 입장 쪽 보완 → 보류 (Mal-Mi-Jal 12-22, 77SONNY77과 상의)
  - [x] `server/ops/changes.py`: 같은 칸을 3번 바꾼 뒤 3번째 → 1번째 순서로 되돌리면 살아 있는 2번째 값이 사라짐
  - [x] Gemini 교차검증 지적 10건: 8건은 재현하고 고침, 2건(입장 화면을 떠난 뒤 타이머, 옛 소켓의 늦은 메시지)은 코드로 확인하고 고침. 큰 것: 응답을 못 받은 쓰기를 다시 해서 행이 겹치거나 옆 행이 지워짐, 순서를 바꿔 되돌리면 행 순서가 바뀜, '이사님' → `UI-24님`, '이 안건 끝나면 회의 종료하죠'에 끝 화면
  - [x] 따로 찾음: 되돌리기를 3번 실패해 포기하면 리셋해도 원본에 남음 → 다음 쓰기가 먼저 마무리. 무작위 시험 18,746회(끊김·응답 유실·순서 바꾼 되돌리기) 모두 원본으로 복원 (가짜 Google)
  - [x] 배포 서버에서 말이 하나도 반영 안 됨 (12-22): AI 키 오류(401) → Mal-Mi-Jal이 Railway 키 교체, 401 사라짐
  - [ ] 키 교체 뒤에도 발화 3개가 모두 `ignore`: 라우터 `max_tokens` 256이 haiku-5-5 생각 분량에 다 쓰인 것으로 추정 → PR `Mal-Mi-Jal/router-thinking-limit` (77SONNY77 파트, Mal-Mi-Jal이 따로 알림). 배포 뒤 분류·지연과 '일주일 미뤄 줘' 확인
  - [x] AI 호출이 실패하면 MISSED 카드에 이유를 띄움 (#73). 전에는 LISTENING만 떠 있었음
  - [x] 모두 나가도 앞 회의록이 남음: 문서 변경이 0개면 초기화를 건너뛰던 조건 때문 → 말이 있으면 비움 (PR `Mal-Mi-Jal/empty-room-clears-talk`). 배포 뒤 확인
  - 한계: 병합된 칸은 행을 지웠다 되돌리면 병합이 풀림, 지운 행을 가리키던 다른 칸의 수식은 `#REF!`로 남음
  - [ ] 77SONNY77 파트 (승인 필요): 선택지 표결에서 엄지가 3번·1번 표로 셈, '찬성합니다'·'반대요' 인식 안 됨, 표결 뒤 편집에 뽑힌 선택지가 안 들어감
- [x] (브랜치 Mal-Mi-Jal/empty-room-reset, PR 올림 11-22, Mal-Mi-Jal 요청 11-22) 모두 나가면 기본 문서로 자동 새 회의. 결정: 짧은 유예(약 5초, 새로고침에 초기화 안 되게 — 11-22 바꿈), 남기기/되돌리기는 PR3 기본값(기본 WBS = 되돌리기, 각자 문서 = 남기기). 길목 = `room.disconnect`가 True이고 남은 접속 0 → `new_meeting`과 같은 `back_to_default(None)`. 확인할 것: 혼자 새로고침해도 초기화되는지(접속이 잠깐 0이 됨), 주인 Google 토큰이 나간 뒤에도 메모리에 남아 '남기기'가 되는지, 데모 재생 중이면 멈추는지
  - 결과: `app.py` `after_disconnect` → 접속 0이면 `EMPTY_ROOM_GRACE_SEC`(기본 5초) 타이머, 다시 붙으면 취소, 새 회의 도중엔 취소 안 함, 문서 바꾸는 중이면 기다림, 이미 기본 문서의 빈 회의면 건너뜀(Google 다시 안 씀), 기다리던 바꾸기 요청 닫음. '새 회의' 버튼과 `start_new_meeting` 공유. 시험 4개 → 전체 139 통과 + SIGALRM 19. 일부러 넣은 버그 4개(유예 뒤 접속 확인 없음 / 빈 회의도 리셋 / 각자 문서도 되돌리기 / 남은 사람 있어도 타이머) 다 잡음. 실제 uvicorn(MOCK): 새로고침(0.5초 뒤 다시 붙음) → 7초 뒤 변경 5개 그대로 / 나가기 → 2초 뒤 5개, 7초 뒤 0개
  - 한계: 혼자 있는데 폰 잠금·네트워크 끊김이 5초 넘으면 새 회의가 열림. 확인 스크립트가 서버 메시지를 안 읽어 닫기가 10초 걸리자 실제로 초기화됨 → 브라우저는 바로 닫힘. 못 본 것: 실제 브라우저·Railway(SEED=google)
- 11-22: Railway `ANTHROPIC_API_KEY` 새 키로 바꿈 (Mal-Mi-Jal). 한도는 워크스페이스 단위 Spend limit
- [x] 11-21~22: 개인정보처리방침 PR #60, MIT 라이선스 PR #62 머지. Picker 'API developer key is invalid'(시크릿 창·다른 사람) → API 키 웹사이트 제한에 `https://docs.google.com/*` 추가 (Picker iframe이 docs.google.com에서 뜸) → 시크릿 창 OK (11-22)

- [ ] 서버 Google 토큰(테스트 모드) 약 7일마다 만료 → 당분간 Mal-Mi-Jal이 매주 `--relogin` 후 Railway `GOOGLE_TOKEN_B64` 갱신 (다음: 11-26 전). 프로덕션 전환 = gitgutgit 동의 (11-21) → '현재 목표'의 #59 뒤 게시 순서대로. 게시하면 7일 만료 없어짐
- 보류 (11-21, Mal-Mi-Jal 결정): 다른 Gmail 실제 확인, TEAM.md 공지 한 줄
- [ ] (PR #57 머지 뒤) Railway 변수 4개: `GOOGLE_OAUTH_CLIENT_JSON`(콘솔 JSON 내용) 또는 `GOOGLE_OAUTH_CLIENT_ID`+`GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_PICKER_API_KEY`, `GOOGLE_PROJECT_NUMBER`
- [ ] (PR #57 머지 뒤) GCP: 웹 OAuth 클라이언트 'JavaScript 원본' + API 키 'HTTP 리퍼러'에 Railway 도메인 추가 (cloudflared 터널로 시연하면 그 주소도. quick tunnel은 주소가 매번 바뀜 → 시연 전 추가)
- [ ] GCP OAuth 동의 화면 '테스트 사용자'에 팀원 Gmail 3명 추가 (안 하면 그 사람은 `access_denied`) → 프로덕션 게시하면 필요 없음
- [ ] 웹 클라이언트 JSON을 다운로드 폴더 → 레포 밖 고정 위치로 옮기고 `.env` `GOOGLE_OAUTH_CLIENT_FILE` 경로 수정 (지금은 `~/Downloads`)
- [ ] (P1) PR2 바꾸기 요청 → 주인 승인 (버튼). PR3 엄지 승인 + 저장/저장 안 함 (`server/gestures/fastpath.py` = 한서 승인, `server/events.py` 새 이벤트 = 팀장 승인)
- [ ] (P0) 회의방+WS / Op 엔진 / 리플레이 — 실제 흐름에서 점검

## 다른 영역 관련

- [ ] `.env.example` — 새 변수 4개 안내 (빈 값) → gitgutgit (상태: 요청 전. PR #57에서는 빼고 `server/sync/GOOGLE_SETUP.md` 6-1절에만 적음. 내 로컬 `.env.example`에 안내 문구 써 둔 변경 있음 — 커밋 안 함)
- [ ] 입장 토큰이 이름만으로 만들어짐 (`server/auth/challenge.py` `make_token`, `/api/join/manual`은 손동작 없이 아무 이름 가능) → 같은 이름이면 같은 토큰 = 같은 사람으로 보임. 문서 고르기는 gsid로 피했지만 다른 기능(표결·승인 등 이름 기준)도 같은 문제 → 팀에 공유할 것 (내 파트라 직접 고칠 수 있지만 영향 범위가 커서 따로)
- [ ] `/api/reset` 토큰 검사 없음 → 주소만 알면 누구나 회의를 지움 (테스트 대본 드롭다운이 씀). 위 입장 토큰 문제와 같이 팀에 공유할 것 (상태: 보류, Mal-Mi-Jal 기억해 둠)
- [ ] LIVE 에디터 op 선택 — '불안정한 결제 테스트 티켓 하나 추가해 줘'가 add_row(보드) 대신 create_ticket(Linear)로 감 → 보드에 안 보임. 제목 뽑기는 잘 됨('불안정한 결제 테스트') → 77SONNY77 (상태: PR 설명에 적음)
- [ ] LIVE 지연 목표 미달 공유: 라우터 1.2초·에디터 2.2초, 첫 호출 콜드 스타트 3.5~8초 → 77SONNY77, gitgutgit (상태: PR 설명에 적음)
- [x] `server/agent/editor.py` `_mock_edit` — (LIVE에선 제목 잘 뽑힘, MOCK만 해당) MOCK에서 '캐시 티켓 추가해줘'가 add_row 제목에 발화 원문 그대로 들어감 → 77SONNY77 (상태: 요청 전. LIVE 에디터면 제목을 뽑아 줄 것으로 예상, 확인 필요)
- [x] `tests/test_google_sheets.py`, `tests/conftest.py` 새 파일 추가 (tests/는 소유 표에 없음, 새 파일만) → gitgutgit 알림 (상태: PR #1 설명에 적음)
- [x] `pyproject.toml`, `uv.lock` — Google 의존성 3개 **추가** (init-collab §2: 추가는 알리기만) → gitgutgit 알림 (상태: PR #1 설명에 적음)

## 완료

### 2026-11-09

- [x] (11:55) 원본 문서 모드 `SEED=google` — `server/sync/google_source.py`(불러오기·칸/문단 단위 쓰기·복원), `google_sheets`/`google_docs` 위임, `outbox.enqueue_restore`, `app.py` 시작·리셋·링크, `room.py`, `replay.py --seed`. `tests/test_google_source.py` 7개 (가짜 Docs가 '서식은 줄바꿈에 붙음' 규칙대로 동작)
- [x] (11:45) 서버 시작·`/api/reset` 때 LIVE LLM 워밍업 — `server/common/warmup.py`, `server/app.py`. 첫 발화 라우터 3.5~8초 → 1.2초 (LIVE). PR #9 merge됨
- [x] (P1) Google Docs 동기화 — `server/sync/google_docs.py`: Doc 안 전용 탭 '회의 노트'(addDocumentTab)만 미러링, 기존 탭 안 건드림. 제목2·글머리·변경 항목 노랑·'· 누가' 회색. `tests/test_google_docs.py` 3개. 화면 📝 버튼은 전용 탭으로 바로 열림
- [x] 팀 공용 Sheet/Doc으로 `.env` 교체 (편집 권한 확인). Sheet는 별도 탭 '스프린트 24 보드'에만 씀
- [x] (P0) B 화면 보드·노트 탭 브라우저 확인 (사용자 확인: 잘 뜸, 12:45). 카메라·마이크는 테스트 환경 없어 미확인
- [x] (P0) cloudflared quick tunnel → web(5173, /api·/ws 프록시) https 접속 확인: 페이지 200, 입장 pass, wss snapshot → 발화 → change.applied (MOCK). 주소는 `results/tunnel_url.txt`(gitignore)에만
- [x] PR #1 main merge (12:20)
- [x] 로컬 폴더를 `gitgutgit/LostAI`에 연결, 브랜치 `Mal-Mi-Jal/sheets-sync` 커밋 4개 → PR #1 (리뷰어 ProfessionalSeaweedDevourer)
- [x] (P0) 서버 시작·`/api/reset` 때 Outbox로 전체 미러링 (`outbox.enqueue_full_sync`, `app.py`) — 첫 발화 동기화 1849ms → 445ms (MOCK). `tests/conftest.py`로 테스트가 실제 Google에 안 쓰게 막음
- [x] (P0) Google Sheets `push` 구현 — `server/sync/google_sheets.py` (탭 통째 미러링 batchUpdate 1회, 셀 메모=출처, 이번 변경 노란색), `tests/test_google_sheets.py` 4개. 발화 → `change.applied` → `sync.ok` 1849ms, 취소 → `change.reverted` → `sync.ok` 505ms (MOCK)
- [x] `notes/Mal-Mi-Jal.md` 생성

## 메모

- 11-21 이 PC: `uv`가 PATH에 없음 (`python -m uv`도 이번엔 안 씀) → `.venv/Scripts/python.exe -m pytest`. pytest·httpx는 `.venv`에 `pip install`로 넣음 (pyproject의 dev 의존성 그대로, 버전 파일 안 바꿈)
- 11-21 Google 웹 클라이언트 secret은 `GOCSPX-`로 시작. SECRET 칸에 JSON 파일 이름을 넣으면 `invalid_client` → `GOOGLE_OAUTH_CLIENT_FILE`에 경로를 넣는다
- 11-21 각자 로그인 토큰·gsid는 서버 메모리에만 → 서버 재시작하면 모두 다시 로그인, 원본은 `.env` 기본 원본으로 (개인 문서를 고른 기록은 `clear_choice`로 지움)
- 11-21 실수: 시험 검증 중 `git checkout -- server/sync/source_api.py`로 되돌리다 커밋 안 한 수정까지 날림 → 직전 백업으로 복구. 일부러 버그 넣어 볼 땐 파일 복사본으로 되돌리기 (`git checkout` 금지)
- 11-21 Git Bash에서 긴 heredoc(파이썬 안 `'''`)이 깨짐 → 스크립트를 파일로 쓰고 실행
- 12:21 PR #11을 main(#8 room.reset 구조)으로 rebase. reset 흐름: room.reset()이 멈춘 뒤의 옛 변경 반환 → enqueue_restore(같은 방) → full_sync → warmup. 복원 sync 이벤트는 utt_id 지움(새 회의 u1과 안 섞이게). 실제 팀 문서: 변경 4개 → 리셋 → 백업과 동일 (Doc·Sheet)
- 주의: 원본 모드에서 서버를 리셋 없이 끄면 회의 중 변경이 원본에 남고, 다음 시작 때 그게 원본으로 읽힌다 (12:05~12:15 STT 테스트 한 줄이 남아 손으로 지움)
- tests/test_server_robustness.py는 Windows에서 SIGALRM 없음 → shim으로 돌림, join_secret 0600 권한 테스트 2개는 Windows라 실패 (main과 같음)
- 이 PC: uv는 `python -m uv`로 실행 (pip --user 설치, PATH에 없음). `pytest.exe`는 Windows 앱 제어 정책에 막힘 → `uv run python -m pytest`
- 환경변수 `GOOGLE_CREDENTIALS` / `GOOGLE_TOKEN`으로 파일 경로를 바꿀 수 있음 (선택, `.env.example`에는 안 넣음 — 루트 파일이라 승인 필요)
- 개발용 Sheet `[meeting-agent] dev sync test (Mal-Mi-Jal)`를 내 Drive에 만들어 `.env` GOOGLE_SHEET_ID에 연결함 (ID는 기록 안 함)
- 동기화 방식: diff 단위 부분 수정 대신 탭 통째 미러링 — Outbox가 늦어도 최신 state로 덮으니 행 추가·삭제·되돌림 순서가 안 꼬임. 행 수가 수백 개 넘으면 다시 볼 것
- 전체 동기화도 Outbox 큐로만 보냄 (app.py에서 직접 Google 호출 금지 → 동시 호출 규칙 유지). payload는 기존 `{target, ms}` 그대로라 계약 변경 없음
- 이전 스모크 테스트는 `.env`의 GOOGLE_SHEET_ID 때문에 실제 Sheet에 쓰고 있었음 → conftest로 수정
- 이 레포 git 작성자: repo-local `Mal-Mi-Jal` + GitHub noreply 이메일 (전역 `namwoo0303`은 안 건드림). gh는 `C:\Program Files\GitHub CLI\gh.exe`
- 이 PC는 Smart App Control On → rollup 네이티브 차단. `npm install --no-save "rollup@npm:@rollup/wasm-node@4.68.0"`로 node_modules만 우회 (package.json 안 바꿈. `npm ci` 다시 하면 재적용 필요). Node는 `C:\Program Files
odejs`
- 터널 띄우기: 서버 `uv run python -m uvicorn server.app:app --port 8000` → web `npx vite --host 0.0.0.0` → `"C:/Program Files (x86)/cloudflared/cloudflared.exe" tunnel --url http://localhost:5173`. quick tunnel은 재시작마다 주소 바뀜
- STT 기본 언어 en-US → ko-KR로 바꿈 (시드가 한국어). `?lang=en-US`로 변경 가능. 영어 시연이면 URL에 붙일 것
- 고친 버그: Room/Outbox 워커가 첫 이벤트 루프에 묶여 TestClient를 두 번 띄우면 두 번째 발화가 멈춤 → `start()`에서 루프가 다르면 다시 만듦 (실서버 영향 없음)
- JOIN_SECRET이 비어 있으면 서버 프로세스마다 토큰 키가 달라짐 → 서버 재시작하면 기존 화면은 다시 입장해야 함
- 팀 공용 Sheet/Doc은 기존 PoC A 내용(WBS, 프로젝트 계획)이 있음 → 우리는 전용 탭에만 쓰고 기존 탭(`시트1`, `Tab 1`)은 안 건드림. 테스트 후 `/api/reset`으로 원상복구함
- ⚠️ 이 노트의 11-09 10:40 ~ 14:30 시각 표기는 실제 시계를 안 보고 적은 추정값이라 틀림 (실제로는 10:26 ~ 11:29 사이 작업). 11:31부터는 `date` 확인 시각
- 회의방 시계 `time.monotonic` → `time.perf_counter` (Windows monotonic 해상도 15.6ms라 지연이 0/16/31ms로만 찍혔음). 이전 로그의 utt*to*\* 숫자는 15ms 단위로 부정확
- 리플레이를 `--realtime` 없이 돌리면 발화가 한꺼번에 들어가 앞 발화 대기 시간이 utt*to*\*에 섞임 → 지연 숫자는 `--realtime`으로
- 11:35 LIVE 측정: 대본 간격(1~2초)보다 처리(3~4초)가 길어서 뒤 발화가 계속 밀림 → 말 → 화면이 대기 때문에 8초. 실제 회의 간격이 더 길면 줄겠지만 시연 대본 간격을 정할 때 고려
- 11:55 Docs 규칙: 문단 서식은 그 문단 끝 줄바꿈에 붙어 있음 → 마지막 문단을 지우려고 앞 줄바꿈을 지우면 앞 문단이 지운 문단 서식을 받음. `_del_range_to_end`에서 앞 문단 서식을 다시 줌
- `.env` SEED=google로 바꿈 (로컬). `.env.example`은 루트 파일이라 안 바꿈 → 안내는 `server/sync/GOOGLE_SETUP.md` 5절
