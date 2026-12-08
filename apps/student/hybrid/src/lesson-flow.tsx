import { createContext, useId, useState, type ReactNode } from 'react';

export const LessonPaused = createContext(false);

export function LessonContinue({ onClick, disabled = false, children = 'كمّل!', unitStart = false }: {
  onClick: () => void;
  disabled?: boolean;
  children?: ReactNode;
  unitStart?: boolean;
}) {
  return <div className="lesson-continue"><button type="button" className="primary" disabled={disabled}
    data-unit-start={unitStart ? '' : undefined} onClick={onClick}>{children}</button></div>;
}

export function LessonIntro({ started, start, disabled = false, children = 'خلّنا نبدأ!' }: {
  started: boolean;
  start: () => void;
  disabled?: boolean;
  children?: ReactNode;
}) {
  return started ? null : <LessonContinue unitStart disabled={disabled} onClick={start}>{children}</LessonContinue>;
}

export function LessonChoices({ options, onAnswer, busy, label = 'اختر إجابتك' }: {
  options: readonly { id: string; label: string }[];
  onAnswer: (id: string) => void;
  busy: boolean;
  label?: string;
}) {
  const [answer, setAnswer] = useState('');
  const choices = useId();
  return <>
    <fieldset className="explorer-options" aria-label={label} disabled={busy}>
      {options.map(option => <label key={option.id}>
        <input type="radio" name={choices} checked={answer === option.id} onChange={() => setAnswer(option.id)} />
        {option.label}
      </label>)}
    </fieldset>
    <LessonContinue disabled={busy || !answer} onClick={() => onAnswer(answer)} />
  </>;
}
