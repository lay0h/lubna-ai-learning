import { type ReactNode, useEffect, useState } from 'react';
import { CompanionMessage } from './companion-message';
import { LessonProgress } from './lesson-progress';
import { LessonChoices, LessonContinue, LessonIntro } from './lesson-flow';
import './detective-v2.css';

type Option = { id: string; label: string };
type Scenario = {
  id: string;
  claim: string;
  mode: string;
  alt?: string;
  assetId?: string | null;
  evidence?: string;
  tool?: string | null;
  options?: Option[];
};
export type StationState = {
  experience: 'detective-v2';
  curriculumVersion: string;
  worldId: string;
  stage: string;
  lessonId: string;
  activityId: string;
  title: string;
  subtitle: string;
  revision: number;
  index: number;
  total: number;
  complete: boolean;
  mastery: null;
  resolved: number;
  firstTryCorrect: number;
  exampleLabel: string;
  current: Scenario | null;
  revealed: boolean;
  solved: boolean;
  feedback: { kind: 'correct' | 'retry'; message: string } | null;
};
export type SecretState = {
  experience: 'detective-v2-secret';
  curriculumVersion: string;
  unlocked: boolean;
  opened: boolean;
  title: string;
  intro: string | null;
  messages: string[];
  mastery: null;
  scored: false;
};
export type DetectiveState = StationState | SecretState;
type Command = 'reveal' | 'answer' | 'next' | 'open';
type Tool = 'multiply' | 'subtract' | 'compare' | 'clock' | 'divide';

const images: Record<string, string> = {
  SC01: new URL('../assets/t11/scene-01.svg', import.meta.url).href,
  SC02: new URL('../assets/t11/scene-02.webp', import.meta.url).href,
  SC03: new URL('../assets/t11/scene-03.svg', import.meta.url).href,
  SC04: new URL('../assets/t11/scene-04.svg', import.meta.url).href,
  SC05: new URL('../assets/t11/scene-05.svg', import.meta.url).href,
  SC06: new URL('../assets/t11/scene-06.svg', import.meta.url).href,
  VI01: new URL('../assets/t11/scene-07.webp', import.meta.url).href,
  VI02: new URL('../assets/t11/scene-08.webp', import.meta.url).href,
  VI03: new URL('../assets/t11/scene-09.webp', import.meta.url).href,
  VI04: new URL('../assets/t11/scene-10.svg', import.meta.url).href,
  VI05: new URL('../assets/t11/scene-11.svg', import.meta.url).href,
  VI06: new URL('../assets/t11/scene-12.webp', import.meta.url).href,
  NU02: new URL('../assets/t11/scene-13.webp', import.meta.url).href,
};

const modes: Record<string, string> = {
  card: 'بطاقة الدليل', book: 'كراسة الدليل', photo: 'صورة من الأرشيف',
  tray: 'صينية الأدلة', magnifier: 'دليل يحتاج تدقيقًا', lab: 'دليل المختبر',
  envelope: 'ظرف المعلومات', blocks: 'لوحة العد', ruler: 'خط الأعداد', clock: 'ساعة المحقق',
};

function NumberTool({ kind }: { kind: Tool }) {
  const [selected, setSelected] = useState<number[]>([]);
  const [baskets, setBaskets] = useState([0, 0, 0]);
  if (kind === 'multiply' || kind === 'subtract') {
    const removal = kind === 'subtract';
    const total = removal ? 12 : 10;
    const count = selected.length;
    return <div className="t11-tool" aria-label={removal ? 'اثنا عشر عنصرًا يمكن إزالة أربعة منها' : 'مجموعتان من خمسة مربعات'}>
      <p>{removal ? 'اضغط على أربعة عناصر لإزالتها.' : 'عدّ المربعات بنفسك، مجموعة مجموعة.'}</p>
      <div className={`t11-tokens ${removal ? 'four' : 'five'}`}>
        {Array.from({ length: total }, (_, index) => {
          const pressed = selected.includes(index);
          const disabled = removal && count >= 4 && !pressed;
          return <button key={index} type="button" className={pressed ? 'marked' : ''} aria-label={`عنصر ${index + 1}`} aria-pressed={pressed} disabled={disabled}
            onClick={() => setSelected(previous => pressed ? previous.filter(value => value !== index) : [...previous, index])}>{pressed ? removal ? '−' : '✓' : ''}</button>;
        })}
      </div>
      <p className="t11-tool-count" aria-live="polite">{removal ? `الباقي: ${new Intl.NumberFormat('ar').format(12 - count)}` : `عدّيت: ${new Intl.NumberFormat('ar').format(count)}`}</p>
    </div>;
  }
  if (kind === 'compare') return <div className="t11-tool">
    <p>شوف مكان العددين على خط الأعداد من صفر إلى ٢٥.</p>
    <svg className="t11-ruler" viewBox="0 0 550 126" role="img" aria-label="خط الأعداد يوضح أن ٢١ يقع بعد ١٥">
      <path d="M25 65 H530" stroke="#897aa2" strokeWidth="4" />
      {Array.from({ length: 26 }, (_, value) => <g key={value}>
        <path d={`M${25 + value * 20} 58 V74`} stroke="#897aa2" strokeWidth="2" />
        {(value % 5 === 0 || value === 21) && <text x={25 + value * 20} y="98" fontSize="14" textAnchor="middle" fill="#493d5c">{new Intl.NumberFormat('ar').format(value)}</text>}
      </g>)}
      <circle cx="325" cy="65" r="8" fill="#bf856c" /><circle cx="445" cy="65" r="8" fill="#6e967d" />
      <text x="325" y="38" textAnchor="middle" fill="#493d5c" fontSize="17">١٥</text>
      <text x="445" y="38" textAnchor="middle" fill="#493d5c" fontSize="17">٢١</text>
    </svg>
  </div>;
  if (kind === 'clock') return <div className="t11-clock">
    <svg viewBox="0 0 220 220" role="img" aria-label="ساعة تشير إلى الخامسة تمامًا">
      <circle cx="110" cy="110" r="98" fill="#fffdf7" stroke="#b5a1d9" strokeWidth="8" />
      {Array.from({ length: 12 }, (_, index) => {
        const number = index + 1;
        const angle = number * Math.PI / 6;
        return <text key={number} x={110 + 77 * Math.sin(angle)} y={116 - 77 * Math.cos(angle)} textAnchor="middle" fontSize="16" fill="#51446c">{new Intl.NumberFormat('ar').format(number)}</text>;
      })}
      <path d="M110 110 V43" stroke="#5c4a8b" strokeWidth="6" strokeLinecap="round" />
      <path d="M110 110 L134 152" stroke="#b98068" strokeWidth="9" strokeLinecap="round" />
      <circle cx="110" cy="110" r="7" fill="#5c4a8b" />
    </svg>
  </div>;
  return <div className="t11-tool">
    <p>وزّع التفاح على السلال بالضغط عليها.</p>
    <p className="t11-tool-count" aria-live="polite">التفاح المتبقي: {new Intl.NumberFormat('ar').format(12 - baskets.reduce((sum, count) => sum + count, 0))}</p>
    <div className="t11-baskets">
      {baskets.map((count, index) => <button type="button" key={index} aria-label={`السلة ${index + 1}: ${count} تفاحات`}
        disabled={baskets.reduce((sum, number) => sum + number, 0) >= 12}
        onClick={() => setBaskets(previous => previous.map((number, position) => position === index ? number + 1 : number))}>
        <span aria-hidden="true">{'🍎'.repeat(count) || '○'}</span><small>السلة {new Intl.NumberFormat('ar').format(index + 1)} · {new Intl.NumberFormat('ar').format(count)}</small>
      </button>)}
    </div>
    <button type="button" className="secondary t11-reset" onClick={() => setBaskets([0, 0, 0])}>أعد التوزيع</button>
  </div>;
}

export function DetectiveV2({ initial, avatar, send, cue }: {
  initial: DetectiveState;
  avatar: ReactNode;
  send: (stage: string, command: string, value?: string) => Promise<DetectiveState>;
  cue: (value: 'challenge' | 'encourage' | 'celebrate') => void;
}) {
  const [state, setState] = useState(initial);
  const [started, setStarted] = useState(
    initial.experience === 'detective-v2' && initial.revision > 1,
  );
  const [reflection, setReflection] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (initial.experience === 'detective-v2' && initial.revision > 1 && initial.current && !initial.revealed) {
      void act('reveal');
    }
  }, []);

  async function act(command: Command, value?: string) {
    if (busy || state.experience !== 'detective-v2') return;
    setBusy(true); setError('');
    try {
      let result = await send(state.stage, command, value);
      setState(result);
      if (command === 'answer') {
        const station = result as StationState;
        setReflection(station.feedback?.message ?? 'خلّنا نبحث عن دليل للمعلومة الجاية.');
        cue('encourage');
        result = await send(state.stage, 'next');
        setState(result);
      } else if (command === 'next') { setReflection(state.feedback?.message ?? ''); cue('challenge'); }
      else if (command === 'reveal') cue('challenge');
      if ((command === 'answer' || command === 'next') && result.experience === 'detective-v2'
          && result.current && !result.revealed) {
        setState(await send(result.stage, 'reveal'));
      }
    } catch (issue) { setError((issue as Error).message || 'تعذّر حفظ التقدم. حاول مرة أخرى.'); }
    finally { setBusy(false); }
  }

  async function openSecret() {
    if (busy || state.experience !== 'detective-v2-secret') return;
    setBusy(true); setError('');
    try { setState(await send('secret', 'open')); cue('celebrate'); }
    catch (issue) { setError((issue as Error).message || 'تعذّر فتح الرسالة. حاول مرة أخرى.'); }
    finally { setBusy(false); }
  }

  if (state.experience === 'detective-v2-secret') return <section className="t11-v2" dir="rtl" lang="ar" aria-label="السر الأخير">
    <LessonProgress current={state.opened ? 1 : 0} total={1} />
    {state.opened
      ? <CompanionMessage scene="secret-complete" message={state.messages.join(' ')} avatar={avatar} state="completion" />
      : <CompanionMessage scene="secret-invitation" message={state.intro ?? 'أنهيت التحقيقات الثلاثة. عندي لك رسالة صغيرة.'} avatar={avatar} state="prompt" />}
    <h2 className="lesson-title">{state.opened ? state.title : 'السر الأخير'}</h2>
    {!state.opened ? <>
      {error && <p className="t11-error" role="alert">{error}</p>}
      <div className="t11-secret-envelope" aria-hidden="true">✉</div>
      <button type="button" className="primary" disabled={busy} onClick={() => void openSecret()}>افتح الرسالة</button>
    </> : null}
  </section>;

  const scenario = state.current;
  if (state.complete || !scenario) return <section className="t11-v2" dir="rtl" lang="ar" aria-label={state.title}>
    <LessonProgress current={state.index + 1} total={state.total} label="تقدّم التحقيق" />
    <CompanionMessage scene="station-complete" message="الحين عرفت كيف تتحقق من كلامي: ابحث عن دليل، وقارنه بالمعلومة قبل ما تصدّقها أو تشاركها." avatar={avatar} state="completion" />
    <h2 className="lesson-title">{state.title}</h2>
  </section>;

  const tool = scenario.tool as Tool | null | undefined;
  return <section className="t11-v2" dir="rtl" lang="ar" aria-label={state.title}>
    <LessonProgress current={state.index + 1} total={state.total} label="تقدّم التحقيق" />
    <CompanionMessage scene={scenario.id} message={!started
      ? 'حان وقت التحقيق! بقول لك بعض المعلومات، لكن مو كل كلامي صحيح. مهمتك تكتشف الحقيقة باستخدام الأدلة. جاهز يا محقق؟'
      : state.feedback?.message ?? (reflection ? `${reflection} المعلومة الجديدة: ${scenario.claim}` : scenario.claim)} avatar={avatar}
      state={started && (state.feedback || reflection) ? 'practice-feedback' : 'prompt'} />
    <h2 className="lesson-title">{state.title}</h2>
    <LessonIntro started={started} start={() => { setStarted(true); void act('reveal'); }}>أنا جاهز!</LessonIntro>
    {started && <>
    {state.feedback && <p className="lesson-question">{scenario.claim}</p>}
    <p className="t11-prepared">{state.exampleLabel}</p>
    {state.revealed && <section className="t11-evidence" aria-label="الدليل">
      {scenario.assetId && images[scenario.assetId] ? <img className="t11-evidence-image" src={images[scenario.assetId]} alt={scenario.alt ?? ''} /> : tool ? <NumberTool key={scenario.id} kind={tool} /> : null}
      {scenario.evidence && <p className="t11-evidence-copy">{scenario.evidence}</p>}
      {!scenario.assetId && !tool && scenario.alt && <p className="t11-evidence-copy">{scenario.alt}</p>}
    </section>}
    {error && <p className="t11-error" role="alert">{error}</p>}
    {!state.revealed ? error
      ? <LessonContinue disabled={busy} onClick={() => void act('reveal')}>أعد تحميل الدليل</LessonContinue>
      : <p role="status">جارٍ فتح الدليل…</p> : <>
      {state.feedback ? <LessonContinue disabled={busy} onClick={() => void act('next')} />
        : <LessonChoices key={scenario.id} label="وش حكمك على المعلومة؟" options={scenario.options ?? []}
          busy={busy} onAnswer={value => void act('answer', value)} />}
    </>}
    </>}
  </section>;
}
