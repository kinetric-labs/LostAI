// 되돌리기 확인창: 버튼을 잘못 눌러 남의 변경까지 지우지 않게 무엇을 되돌리는지 보이고 한 번 묻는다. author: Mal-Mi-Jal
import { useEffect } from "react";
import { createPortal } from "react-dom";

export function UndoDialog({ what, by, count, onYes, onClose }: { what: string; by: string; count: number; onYes: () => void; onClose: () => void }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return createPortal(
    <div className="dp-overlay" onClick={onClose}>
      {/* 창 안의 키는 벽 단축키(Enter 입력, M 마이크)와 뒤의 회의록 창(Esc)으로 새지 않게 막는다 */}
      <div className="dp-modal undo-ask" role="alertdialog" aria-modal="true" aria-label="되돌리기 확인" onClick={(e) => e.stopPropagation()}
           onKeyDown={(e) => { e.stopPropagation(); if (e.key === "Escape") onClose(); }}>
        <h2>이 변경을 되돌릴까요?</h2>
        <p><b>{by}</b> · {what}</p>
        {count > 1 && <p className="dp-warn">함께 바뀐 {count}곳이 모두 되돌아가요.</p>}
        <div className="dp-actions">
          <button className="btn" onClick={onClose}>취소</button>
          <button className="btn primary" autoFocus onClick={onYes}>↩ 되돌리기</button>
        </div>
      </div>
    </div>, document.body);
}
