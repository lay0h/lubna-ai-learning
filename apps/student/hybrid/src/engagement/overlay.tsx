import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { emptyBoard, playRound, result } from './tic-tac-toe.mjs';
import './support.css';

type Reaction = 'rest' | 'celebrate' | 'encourage' | 'challenge';
const boardNames = ['أعلى يمين', 'أعلى وسط', 'أعلى يسار', 'وسط يمين', 'الوسط', 'وسط يسار', 'أسفل يمين', 'أسفل وسط', 'أسفل يسار'];

export function EngagementSupportOverlay({ name, close, companion }: {
  name?: string;
  close: () => void;
  companion: (reaction: Reaction) => ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const [mode, setMode] = useState<'offer' | 'break' | 'game'>('offer');
  const [board, setBoard] = useState(emptyBoard);
  const [strategic, setStrategic] = useState(false);
  const outcome = result(board);
  const hasMoves = board.some(Boolean);
  const message = outcome === 'X' ? 'كفو! فزت هالمرة!' :
    outcome === 'O' ? 'هالمرة فزت أنا. نلعب مرة ثانية؟' :
    outcome === 'draw' ? 'تعادلنا! كانت جولة حلوة.' : 'أنت X وأنا O. دورك!';
  const reaction = mode !== 'game' ? 'rest' :
    outcome === 'X' ? 'celebrate' : outcome ? 'encourage' : 'challenge';

  useLayoutEffect(() => {
    const panel = dialog.current!;
    const previous = document.activeElement;
    panel.showModal();
    return () => {
      panel.close();
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus({ preventScroll: true });
    };
  }, []);
  useEffect(() => title.current?.focus({ preventScroll: true }), [mode]);

  return <dialog ref={dialog} dir="rtl" className="engagement-overlay" aria-labelledby="engagement-title"
    onCancel={event => { event.preventDefault(); close(); }}>
    <div className="engagement-panel">
      <button type="button" className="back engagement-dismiss" aria-label="إغلاق المساندة"
        onClick={close}>×</button>
      <div className={`engagement-hero engagement-${mode}`}>
        <div className="engagement-avatar" inert>{companion(reaction)}</div>
        <h2 ref={title} id="engagement-title" tabIndex={-1}>
          {mode === 'offer' ? `هلا${name ? ` يا ${name}` : ''}! كيفك؟ ودّك نغير الجو شوي؟` :
            mode === 'break' ? 'خذ راحتك. أنا هنا إذا ودّك تكمل.' : 'نلعب إكس أو؟'}
        </h2>
      </div>
      {mode === 'offer' && <div className="engagement-actions">
        <button type="button" className="primary" onClick={() => setMode('break')}>ناخذ بريك</button>
        <button type="button" className="secondary" onClick={() => setMode('game')}>نلعب شوي</button>
        <button type="button" className="secondary" onClick={close}>نكمل</button>
      </div>}
      {mode === 'game' && <>
        <p role="status">{message}</p>
        <label className="engagement-difficulty">مستوى اللعب <select value={strategic ? 'normal' : 'easy'}
          disabled={hasMoves && !outcome} onChange={event => setStrategic(event.currentTarget.value === 'normal')}>
          <option value="easy">سهل</option><option value="normal">عادي</option>
        </select></label>
        <div className="engagement-game-board" role="group" aria-label="لوحة إكس أو">
          {board.map((cell, index) => <button type="button" key={index} data-mark={cell ?? undefined}
            aria-disabled={Boolean(outcome || cell)} aria-label={`${boardNames[index]}، ${cell ?? 'فاضي'}`}
            onClick={() => setBoard(current => playRound(current, index, strategic))}>{cell}</button>)}
        </div>
      </>}
      {mode !== 'offer' && <div className="engagement-actions">
        {mode === 'game' && <button type="button" className="secondary" onClick={() => setBoard(emptyBoard())}>جولة ثانية</button>}
        <button type="button" className="primary" onClick={close}>نكمل الدرس</button>
      </div>}
    </div>
  </dialog>;
}
