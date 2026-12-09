import { useRef, useState, type ReactNode } from 'react';
import { CompanionMessage } from './companion-message';
import './micro-activity.css';

export const microSkills: Readonly<Record<string, ReadonlyArray<readonly [string, string]>>> = {
  discover_ai: [
    ['DA-01', 'أمثلة من حولنا'], ['t13-human-responsibility', 'من يتخذ القرار؟'],
    ['t13-responsible-use', 'استخدام مسؤول'],
  ],
  visual_intelligence: [
    ['t13-class-balance', 'توازن الصور'], ['VI-02', 'الألوان والبكسل'],
    ['t13-label-quality', 'تسميات الصور'], ['t13-prediction-errors', 'أخطاء التوقع'],
  ],
  language_lab: [
    ['t13-word-context', 'معنى الكلمة'], ['t13-word-pattern', 'أنماط الكلمات'],
    ['t13-word-prediction', 'توقع الكلمة التالية'],
  ],
  ai_detective: [['t13-claim-status', 'التحقق من ادعاء'], ['t13-relevant-evidence', 'الدليل المناسب']],
  prompt_lab: [['t13-prompt-improvement', 'تحسين الطلب'], ['t13-prompt-context', 'السياق الناقص']],
};

type Theme = 'gaming' | 'football';
type Answers = Record<string, string | string[]>;
export type MicroCommand =
  | { action: 'micro-next'; skill: string; after?: string; practice?: boolean; interest?: Theme; lesson?: string }
  | { action: 'micro-attempt'; challenge: string; answers: Answers }
  | { action: 'micro-hint'; challenge: string }
  | { action: 'micro-reflection'; challenge: string; text: string };

type Outcome = { score: number; maximum: number; correct: boolean; feedback: string };
type Part = { id: string; type: 'single' | 'set' | 'number'; label: string; options: { id: string; label: string }[] };
type MissionVisual = { title: string; caption: string; rows: { label: string; count: number; symbol: string }[] };
type Mission = {
  id: string;
  source: string;
  fallback: boolean;
  instruction: { message_ar: string; explanation?: string };
  challenge: { story: string; instructions: string; mode: string; difficulty: number;
    illustrative: boolean; hint_available: boolean; parts: Part[]; visual?: MissionVisual };
  hint: string | null;
  last_attempt: Outcome | null;
  reflection_feedback?: string | null;
};
type Serve = Mission | { status: 'no_fresh_assessment' };

export function MicroActivity({ skill, send, cue, avatar, context }: {
  skill: string;
  send: <T>(command: MicroCommand) => Promise<T>;
  cue: (value: 'challenge' | 'encourage' | 'celebrate') => void;
  avatar?: ReactNode;
  context?: { lesson: string; message: string };
}) {
  const [mission, setMission] = useState<Mission>();
  const [answers, setAnswers] = useState<Answers>({});
  const [busy, setBusy] = useState(false);
  const [interest, setInterest] = useState<Theme>();
  const [exhausted, setExhausted] = useState(false);
  const [error, setError] = useState('');
  const [reflection, setReflection] = useState('');
  const [reflectionFeedback, setReflectionFeedback] = useState('');
  const [editing, setEditing] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const running = useRef(false);

  async function run(operation: () => Promise<void>) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setError('');
    try { await operation(); }
    catch (problem) { setError((problem as Error).message); }
    finally { running.current = false; setBusy(false); }
  }

  function next(after?: string, practice = false) {
    return run(async () => {
      const result = await send<Serve>({ action: 'micro-next', skill, after, practice, interest, lesson: context?.lesson });
      if ('status' in result) {
        setExhausted(true);
        return;
      }
      setAnswers({});
      setReflection('');
      setReflectionFeedback(result.reflection_feedback ?? '');
      setMission(result);
      setEditing(false);
      cue('challenge');
      heading.current?.focus();
    });
  }

  function choose(part: Part, value: string) {
    setAnswers(previous => {
      const prior = previous[part.id];
      const selection = Array.isArray(prior) ? prior : [];
      const choice = part.type === 'single' ? value : selection.includes(value)
        ? selection.filter(item => item !== value) : [...selection, value].slice(-2);
      return { ...previous, [part.id]: choice };
    });
  }

  const task = mission?.challenge;
  const graded = mission?.last_attempt;
  const complete = task?.parts.every(part => {
    const answer = answers[part.id];
    return part.type === 'set' ? Array.isArray(answer) && answer.length === 2
      : typeof answer === 'string' && answer.length > 0;
  });
  const levels = ['اكتشف', 'طبّق', 'تحقّق'];
  return <section className="micro-mission question" dir="rtl" aria-labelledby="micro-title" aria-busy={busy}>
    <h2 ref={heading} tabIndex={-1} id="micro-title">مهمّة مع لُبنى</h2>
    {!mission && !exhausted && <>
      {context && avatar ? <CompanionMessage scene={context.lesson} message={context.message} avatar={avatar} />
        : <p>{context?.message ?? 'ألغاز قصيرة تساعدك تجرّب فكرة وتكتشف الدليل.'}</p>}
      {!context && <label className="micro-skill-picker">أمثلة تهمّني
        <select value={interest ?? ''} onChange={event => {
          const value = event.target.value;
          setInterest(value === 'gaming' || value === 'football' ? value : undefined);
        }}>
          <option value="">أي مثال</option><option value="football">كرة القدم</option><option value="gaming">الألعاب</option>
        </select>
      </label>}
      <div className="micro-actions">
        <button type="button" className="primary" disabled={busy} onClick={() => void next()}>افتح المهمة</button>
        {!context && <button type="button" className="secondary" disabled={busy} onClick={() => void next(undefined, true)}>تدرّب أولًا</button>}
      </div>
    </>}
    {mission && task && <>
      <p className="micro-level">{levels[task.difficulty - 1]} · {task.mode === 'guided' ? 'تدريب مع لُبنى' : 'جرّب بنفسك'}</p>
      {avatar ? <CompanionMessage scene={mission.id} message={mission.instruction.message_ar} avatar={avatar} />
        : <p>{mission.instruction.message_ar}</p>}
      {mission.instruction.explanation && <p className="micro-clue">{mission.instruction.explanation}</p>}
      <p>{task.story}</p>
      {task.visual && <figure className="micro-visual">
        <figcaption><strong>{task.visual.title}</strong>{task.visual.caption && <span>{task.visual.caption}</span>}</figcaption>
        <dl>{task.visual.rows.map(row => <div key={row.label}>
          <dt>{row.label}</dt>
          <dd><bdi>{row.count}</bdi><span className="micro-visual-marks" aria-hidden="true">
            {Array.from({ length: Math.min(20, Math.max(0, row.count)) }, (_, index) =>
              <span className="micro-visual-mark" key={index}>{row.symbol}</span>)}
          </span></dd>
        </div>)}</dl>
      </figure>}
      <p id="micro-scenario"><strong>{task.instructions}</strong></p>
      {task.illustrative && <p className="micro-note">بيانات توضيحية للمهمّة</p>}
      {mission.fallback && <p className="micro-note">هذه مهمّة من بنك لَبِنة.</p>}
      {(!graded || editing) && <div className="micro-response" role="group" aria-describedby="micro-scenario">
        {task.parts.map(part => <fieldset key={part.id} disabled={busy}>
          <legend>{part.label}</legend>
          {part.type === 'number' && <label className="micro-option">اكتب العدد
            <input inputMode="numeric" maxLength={3} value={String(answers[part.id] ?? '')}
              onChange={event => {
                const digits = event.target.value.replace(/[٠-٩۰-۹]/g, value =>
                  String(value.charCodeAt(0) % 16)).replace(/[^0-9]/g, '');
                setAnswers(previous => ({ ...previous, [part.id]: digits }));
              }} />
          </label>}
          {part.options.map(option => {
            const value = answers[part.id];
            return <label className="micro-option" key={option.id}>
              <input type={part.type === 'single' ? 'radio' : 'checkbox'} name={part.id}
                checked={Array.isArray(value) ? value.includes(option.id) : value === option.id}
                onChange={() => choose(part, option.id)} />
              {option.label}
            </label>;
          })}
        </fieldset>)}
        <button type="button" className="primary" disabled={!complete || busy} onClick={() => void run(async () => {
          const outcome = await send<Outcome>({ action: 'micro-attempt', challenge: mission.id, answers });
          setMission({ ...mission, last_attempt: outcome });
          setEditing(false);
          cue(outcome.correct ? 'celebrate' : 'encourage');
          heading.current?.focus();
        })}>تحقّق من اختياري</button>
      </div>}
      {task.hint_available && !mission.hint && !graded &&
        <button type="button" className="secondary" disabled={busy} onClick={() => void run(async () => {
          const result = await send<{ hint: string }>({ action: 'micro-hint', challenge: mission.id });
          setMission({ ...mission, hint: result.hint });
          cue('encourage');
        })}>أحتاج تلميحًا</button>}
      {mission.hint && <p className="micro-clue" role="status">{mission.hint}</p>}
      {graded && !editing && <>
        <div className="micro-clue" role="status">
          <p>{graded.correct ? 'اختيارك يطابق الدليل.' : 'خلّنا نراجع الدليل مع لُبنى.'}</p>
          {graded.maximum > 1 && <p>{graded.score} من {graded.maximum} أجزاء صحيحة</p>}
          <p>{graded.feedback}</p>
        </div>
        <div className="micro-actions">
          {!exhausted && <button type="button" className="primary" disabled={busy} onClick={() => void next(mission.id)}>مهمّة جديدة</button>}
          {task.mode === 'guided' && !graded.correct &&
            <button type="button" className="secondary" disabled={busy} onClick={() => { setAnswers({}); setEditing(true); }}>أجرّب مرة ثانية</button>}
        </div>
        {reflectionFeedback ? <p role="status">{reflectionFeedback}</p> : <details>
          <summary>أشرح فكرتي للُبنى</summary>
          <label>كيف عرفت؟ جملة قصيرة بدون أسماء أو معلومات خاصة.
            <textarea maxLength={220} value={reflection} onChange={event => setReflection(event.target.value)} />
          </label>
          <button type="button" className="secondary" disabled={busy || !reflection.trim()} onClick={() => void run(async () => {
            const response = await send<{ feedback: string }>({ action: 'micro-reflection', challenge: mission.id, text: reflection });
            setReflection('');
            setReflectionFeedback(response.feedback);
          })}>أرسل فكرتي</button>
        </details>}
      </>}
    </>}
    {busy && <p role="status">لُبنى تجهّز مهمّتك…</p>}
    {exhausted && <p role="status">استكشفت كل المهمّات المتاحة الآن.</p>}
    {error && <p className="notice" role="alert">{error}</p>}
  </section>;
}
