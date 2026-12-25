// 몇 명이 화면을 열고(visit), 회의에 들어오고(start), 회의를 끝냈는지(done) 세 가지만 팀 홈페이지(kinetriclabs.com)에 알린다.
// 보내는 것은 단계 이름과 어디서 왔는지(document.referrer)뿐이다. 이름, 말, 문서는 보내지 않는다.
// 대표 주소에서 열었을 때만 보낸다. 각자 PC, 터널, 다른 사람이 띄운 사본은 아무것도 보내지 않는다.
// 받는 쪽: KINETRIC_Homepage 의 worker/config.js. 대표 주소가 바뀌면 거기 origins 와 아래 ADDRESS 를 같이 고친다.
// 확인: web/scripts/usage_check.ts. author: ProfessionalSeaweedDevourer
import { useEffect, useRef } from "react";
import type { RoomView } from "../core/reducer";
import { useRoom } from "../core/store";
import { isMeetingEnd } from "./meetingEnd";

const ADDRESS = "https://lostai.kinetriclabs.com";
const COUNTER = "https://kinetriclabs.com/api/hit";
const told = new Set<string>(); // 화면을 한 번 여는 동안 단계마다 한 번만

export function tell(step: "visit" | "start" | "done") {
  if (location.origin !== ADDRESS || navigator.webdriver || told.has(step)) return; // webdriver = 자동 조작 브라우저
  told.add(step);
  navigator.sendBeacon(COUNTER, JSON.stringify({ step, ref: document.referrer }));
}

/** 한 사람이 회의에 머문 동안. last = 여기까지 본 이벤트 번호, spoke = 누가 말했나, ended = 회의를 끝내는 말이 나왔나 */
export interface Stay { last: number; spoke: boolean; ended: boolean }

/** 들어오기 전의 말과, 데모 대본이 대신 하는 말(참석자가 아닌 화자)은 세지 않는다. */
export function follow(stay: Stay | null, v: Pick<RoomView, "events" | "participants">): Stay {
  const last = v.events.at(-1)?.seq ?? 0;
  if (!stay) return { last, spoke: false, ended: false };
  const seen = last < stay.last ? 0 : stay.last; // 새 회의는 번호를 1부터 다시 센다
  const said = v.events.filter((e) => e.seq > seen && e.type === "utterance.final" && Object.hasOwn(v.participants, e.payload.speaker));
  return { last, spoke: stay.spoke || said.length > 0, ended: stay.ended || said.some((e) => isMeetingEnd(String(e.payload.text))) };
}

/** 회의 화면 옆에 둔다. 그리는 것은 없다. 끝 = 끝내는 말이 나옴, 또는 말이 오간 회의에서 나가거나 탭을 닫음. */
export function MeetingUsage() {
  const v = useRoom();
  const stay = useRef<Stay | null>(null);
  useEffect(() => {
    if (!v.state) return; // 아직 연결 중
    tell("start");
    stay.current = follow(stay.current, v);
    if (stay.current.ended) tell("done");
  }, [v]);
  useEffect(() => {
    const leave = () => { if (stay.current?.spoke) tell("done"); };
    window.addEventListener("pagehide", leave);
    return () => { window.removeEventListener("pagehide", leave); leave(); };
  }, []);
  return null;
}
