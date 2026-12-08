import { useState } from 'react';
import type { ReactNode } from 'react';
import { CompanionMessage } from './companion-message';
import { LessonProgress } from './lesson-progress';
import { LessonChoices, LessonIntro } from './lesson-flow';
import { StationProp } from './station_prop';
import { VisualDA01 } from './da01-visual';
import type { VisualStep } from './da01-visual';
import { VisualDA02 } from './da02-visual';
import type { HumanVisualStep } from './da02-visual';
import { VisualDA03 } from './da03-visual';
import type { SafetyStep } from './da03-visual';
import { VisualDA04 } from './da04-visual';
import type { ExplorerStep } from './da04-visual';

export const discoveryStages = ['ai-around-me', 'human-vs-ai', 'responsible-ai', 'explorer-challenge'];
const interestsAr = {
  art_design: 'الرسم والتصميم', science: 'العلوم والتجارب', nature: 'الحيوانات والطبيعة', space: 'الفضاء',
  robotics: 'الروبوتات', stories: 'القصص', sports: 'الرياضة', puzzles: 'الألغاز',
};
type Option = { id: string; label: string };
type Branch = { id: string; choiceAr: string; possibleOutcomeAr: string };
export type DiscoveryState = {
  version: string; title: string; index: number; total: number; complete: boolean;
  canReassess?: boolean; teachingCount?: number; feedback?: string;
  previewEvidence?: { actions: number; reasons: number; items: number };
  explorerComplete?: string;
  preview?: boolean;
  step?: (VisualStep | (Omit<VisualStep, 'cards'> & HumanVisualStep)) & {
    title?: string; instruction?: string; sceneId?: string; options?: Option[]; branches?: Branch[]; reason?: boolean;
    explorer?: boolean; explorerButton?: string;
  };
};
const phases: Record<string, string> = {
  learn: 'تعلّم مع لَبِنة', 'self-check': 'كيف كان الشرح؟', formative: 'نجرب مع بعض',
  practice: 'جرّب بنفسك', mastery: 'تحقق من فهمك', synthesis: 'مهمة المستكشف',
};

function Comparison({ scene, changed }: { scene: string; changed: boolean }) {
  const demonstrations: Record<string, { signs: string[]; labels: string[] }> = {
    doors: { signs: [changed ? '🛒' : '🚶', '🚪', '🚪'], labels: ['اللي يمرّ', changed ? 'فتحة أوسع' : 'فتحة عادية', 'فتحة ثابتة'] },
    music: { signs: [changed ? '🏃' : '📖', changed ? '♪ ♫' : '♫ ♪', 'أ ب ت'], labels: ['سبب الاستماع', 'الرف اللي يقترح', 'الرف الأبجدي'] },
    'garden-stage': { signs: [changed ? '· ⚽' : '⚽ ·', changed ? '↖' : '↗', '↑ ↱'], labels: ['مكان الكرة', 'طريق الروبوت الأول', 'الخطوات المحفوظة'] },
  };
  const demo = demonstrations[scene];
  if (!demo) return null;
  return <div className="discovery-comparison" aria-live="polite">
    {demo.signs.map((sign, index) => <div key={index}><b aria-hidden="true">{sign}</b><span>{demo.labels[index]}</span></div>)}
  </div>;
}

export function DiscoveryPreview({ stage, initial, send, cue, avatar }: {
  stage: string; initial: DiscoveryState;
  avatar: ReactNode;
  send: (command: string, value?: string, interests?: string[]) => Promise<DiscoveryState>;
  cue: (name: 'encourage' | 'celebrate' | 'challenge') => void;
}) {
  const [state, setState] = useState(initial);
  const [interests, setInterests] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [branch, setBranch] = useState<Branch>();
  const [moving, setMoving] = useState(false);
  const [revision, setRevision] = useState(0);
  const [interestTrail, setInterestTrail] = useState<string[]>([]);
  const [unitStarted, setUnitStarted] = useState(initial.index > 0 || initial.complete);
  const step = state.step;
  const preview = state.preview !== false;
  const lines = step ? (typeof step.text === 'string' ? step.text.split('\n') : step.text) : [];
  const phase = step?.phase ?? '';
  const introStep = phase === 'visual-intro' || phase === 'safety-intro' || !!step?.explorerButton;
  const showActivity = !introStep && (unitStarted || state.index > 0);
  const startLabel = step?.explorerButton ?? (
    phase === 'visual-intro' ? 'يلا نكتشف!' : phase === 'safety-intro' ? (step as SafetyStep).buttonLabel : undefined
  );
  const conclusions: Record<string, string> = {
    'ai-around-me': 'شفت الفرق؟ مو كل جهاز أو برنامج يستخدم الذكاء الاصطناعي!',
    'human-vs-ai': 'أنا أستخدم إشارات زي الأشياء اللي تختارها عشان أقترح عليك. وأنت تقرر إذا كان اقتراحي يناسبك.',
    'responsible-ai': 'تذكّر: نحافظ على معلوماتنا الخاصة، ونتأكد من الكلام قبل ما نصدّقه أو نشاركه.',
  };
  const companionMessage = state.complete
    ? state.explorerComplete || conclusions[stage] || 'خلصت النشاط!'
    : introStep ? lines.join(' ') : state.feedback ?? (
    phase === 'visual-discover' ? 'ممكن جهازين يسوّون الشي نفسه، وكل واحد يشتغل بطريقة مختلفة. تعال نشوف كيف يفرق الذكاء الاصطناعي بينهم.' :
    phase === 'safety-discover' ? 'أحيانًا أقول معلومة غلط أو يطلب مني أحد شيء خاص. خلّنا نشوف متى نتأكد ومتى نوقف.' :
    stage === 'human-vs-ai' && step?.phase === 'human-comparisons' ? 'أنت تتعلّم من اللي تعيشه وتحسّ فيه. أنا أستخدم أمثلة تساعدني ألاحظ الأنماط. تعال نشوف الفرق!' :
    stage === 'human-vs-ai' && step?.phase === 'human-interests' ? 'لما تختار شيء تحبه، تعطيني إشارة تساعدني أقترح شيء يناسبك. جرّب تغيّر اهتمامك وشوف وش يصير للاقتراح!' :
    stage === 'human-vs-ai' && step?.phase === 'human-practice' ? 'يلا نجرب مع بعض!' :
    stage === 'human-vs-ai' && step?.phase === 'human-assessment' ? 'خذ وقتك وفكّر في السؤال.' :
    step?.instruction || (step?.number ? 'خذ وقتك وفكّر في اللي شفته.' : (step?.branches ? lines[0] : lines.join(' ')) || step?.title) || state.title
  );
  async function command(name: string, value?: string) {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      const next = await send(name, value, name === 'reset' ? interests : undefined);
      if (stage === 'human-vs-ai' && state.step?.phase === 'human-interests' && name === 'answer' && value) {
        setInterestTrail(previous => previous[previous.length - 1] === value ? previous : [...previous, value]);
      }
      setState(next);
      if (name === 'reset') setUnitStarted(false);
      setRevision(value => value + 1);
      setBranch(undefined);
      setMoving(false);
      cue(next.complete ? 'celebrate' : next.feedback ? 'encourage' : 'challenge');
    } catch (ex) { setError((ex as Error).message); }
    finally { setBusy(false); }
  }
  return <section className="discovery-player" dir="rtl" aria-labelledby="discovery-heading" aria-busy={busy}>
    {preview && <div className="discovery-toolbar"><span>معاينة المطوّر المحلية</span></div>}
    <LessonProgress label={preview ? 'تقدّم المعاينة' : 'تقدّم النشاط'} current={state.index + 1} total={state.total} />
    <CompanionMessage scene={step?.sceneId ?? step?.phase ?? state.title} message={companionMessage} avatar={avatar}
      state={state.complete ? 'completion' : state.feedback ? 'practice-feedback' : step?.phase.includes('assessment') ? 'prompt' : 'explain'} />
    <h2 id="discovery-heading" className="lesson-title">{state.title}</h2>
    {preview && <details>
      <summary>أدوات المعاينة</summary>
      <fieldset>
        <legend>اهتمامات خطة جديدة</legend>
        {Object.entries(interestsAr).map(([key, label]) => <label key={key}>
          <input type="checkbox" checked={interests.includes(key)}
            onChange={() => setInterests(old => old.includes(key) ? old.filter(item => item !== key) : [...old, key])} />{label}
        </label>)}
      </fieldset>
      <div className="discovery-controls">
        <button disabled={busy} onClick={() => void command('reset')}>أعد المرحلة بهذه الاهتمامات</button>
        <button disabled={busy} onClick={() => void command('resume')}>استأنف المعاينة</button>
        {Array.from({ length: state.teachingCount ?? 0 }, (_, index) =>
          <button key={index} disabled={busy} onClick={() => void command('scene', String(index))}>مشهد {index + 1}</button>)}
      </div>
    </details>}
    {error && <p role="alert">{error}</p>}
    {state.complete && <section>
      {state.canReassess && <button disabled={busy} className="primary" onClick={() => void command('reassess')}>جرّب مواقف جديدة للمفاهيم نفسها</button>}
    </section>}
    {step && !state.complete && <LessonIntro started={showActivity} disabled={busy}
      start={() => { if (introStep) void command('next'); else setUnitStarted(true); }}>
      {startLabel}
    </LessonIntro>}
    {showActivity && step?.phase.startsWith('visual-') && <VisualDA01 key={revision} step={step as VisualStep} busy={busy} send={command} />}
    {showActivity && step?.phase.startsWith('human-') && <VisualDA02 key={revision} step={{ ...step, interestTrail }} busy={busy} send={command} />}
    {showActivity && step?.phase.startsWith('safety-') && <VisualDA03 key={revision} step={step as SafetyStep} busy={busy} send={command} />}
    {showActivity && step?.explorer && <VisualDA04 step={step as ExplorerStep} busy={busy} send={command} />}
    {showActivity && step && !step.explorer && !/^(visual|human|safety)-/.test(step.phase) && <section className="discovery-step" aria-label={phases[step.phase]}>
      <h3>{step.title || phases[step.phase]}</h3>
      {(step.phase === 'learn' || step.phase === 'synthesis') && <div className="discovery-stage">
        {step.sceneId ? <Comparison scene={step.sceneId} changed={moving} /> : <div className={'discovery-props' + (moving ? ' moved' : '')} aria-hidden="true">
          <StationProp id={stage} /><b>{stage === 'ai-around-me' ? '⚽' : stage === 'responsible-ai' ? '💬' : '✦'}</b>
        </div>}
        {step.sceneId && <button className="secondary" type="button" aria-pressed={moving}
          onClick={() => setMoving(old => !old)}>جرّب الحركة</button>}
      </div>}
      {step.phase === 'learn' && branch && <p className="discovery-dialogue" aria-live="polite">{branch.possibleOutcomeAr}</p>}
      {step.branches && <div className="discovery-options">
        {step.branches.map(option => <button key={option.id} aria-pressed={branch?.id === option.id}
          onClick={() => setBranch(option)}>{option.choiceAr}</button>)}
        {branch && lines[1] && <p>{lines[1]}</p>}
      </div>}
      {step.options && <LessonChoices key={revision} options={step.options} busy={busy}
        label={step.reason ? 'ليه اخترت كذا؟' : undefined} onAnswer={choice => void command('answer', choice)} />}
      {step.phase === 'learn' && <button className="primary" disabled={busy}
        onClick={() => void command('next')}>كمّل مع لَبِنة</button>}
    </section>}
  </section>;
}
