import { useState } from 'react';
import type { ReactNode } from 'react';
import { CompanionMessage } from './companion-message';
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
    title?: string; sceneId?: string; options?: Option[]; branches?: Branch[]; reason?: boolean;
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

export function DiscoveryPreview({ stage, initial, send, close, cue, avatar }: {
  stage: string; initial: DiscoveryState;
  avatar: ReactNode;
  send: (command: string, value?: string, interests?: string[]) => Promise<DiscoveryState>;
  close: () => void;
  cue: (name: 'encourage' | 'celebrate' | 'challenge') => void;
}) {
  const [state, setState] = useState(initial);
  const [interests, setInterests] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [dialogue, setDialogue] = useState(0);
  const [branch, setBranch] = useState<Branch>();
  const [moving, setMoving] = useState(false);
  const [revision, setRevision] = useState(0);
  const [interestTrail, setInterestTrail] = useState<string[]>([]);
  const step = state.step;
  const preview = state.preview !== false;
  const lines = step ? (typeof step.text === 'string' ? step.text.split('\n') : step.text) : [];
  const companionMessage = state.feedback ?? (
    stage === 'human-vs-ai' && step?.phase === 'human-comparisons' ? 'تعال نشوف الفرق بيني وبينك!' :
    stage === 'human-vs-ai' && step?.phase === 'human-interests' ? 'تتوقع كيف تعرف التطبيقات وش يعجبك؟ اختر شيء تحبه وخلّنا نجرب!' :
    stage === 'human-vs-ai' && step?.phase === 'human-practice' ? 'يلا نجرب مع بعض!' :
    stage === 'human-vs-ai' && step?.phase === 'human-assessment' ? 'خذ وقتك وفكّر في السؤال.' :
    state.complete ? (state.explorerComplete || 'خلصت النشاط!') :
    step?.title || lines[dialogue] || state.title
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
      setRevision(value => value + 1);
      setDialogue(0);
      setBranch(undefined);
      setMoving(false);
      cue(next.complete ? 'celebrate' : next.feedback ? 'encourage' : 'challenge');
    } catch (ex) { setError((ex as Error).message); }
    finally { setBusy(false); }
  }
  return <section className="discovery-player" dir="rtl" aria-labelledby="discovery-heading" aria-busy={busy}>
    <div className="discovery-toolbar">
      {preview && <span>معاينة المطوّر المحلية</span>}
      <button className="secondary" onClick={close}>رجوع إلى العالم</button>
    </div>
    <h2 id="discovery-heading">{state.title}</h2>
    <progress aria-label={preview ? 'تقدّم المعاينة' : 'تقدّم النشاط'} max={state.total} value={state.index} />
    <CompanionMessage scene={step?.sceneId ?? step?.phase ?? state.title} message={companionMessage} avatar={avatar}
      state={state.complete ? 'completion' : state.feedback ? 'practice-feedback' : step?.phase.includes('assessment') ? 'prompt' : 'explain'} />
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
      <h3>{state.explorerComplete || (preview ? 'خلصت المعاينة!' : 'خلصت النشاط!')}</h3>
      {preview && <p>نتيجة للتجربة المحلية فقط.</p>}
      {state.previewEvidence && <p>
        الاختيارات المناسبة {state.previewEvidence.actions} / {state.previewEvidence.items} ·
        الأسباب المناسبة {state.previewEvidence.reasons} / {state.previewEvidence.items}
      </p>}
      {state.canReassess && <button disabled={busy} className="primary" onClick={() => void command('reassess')}>جرّب مواقف جديدة للمفاهيم نفسها</button>}
      <button disabled={busy} className="secondary" onClick={() => void command(preview ? 'reset' : 'restart')}>ابدأ من جديد</button>
    </section>}
    {step?.phase.startsWith('visual-') && <VisualDA01 key={revision} step={step as VisualStep} busy={busy} send={command} />}
    {step?.phase.startsWith('human-') && <VisualDA02 key={revision} step={{ ...step, interestTrail }} busy={busy} send={command} />}
    {step?.phase.startsWith('safety-') && <VisualDA03 key={revision} step={step as SafetyStep} busy={busy} send={command} />}
    {(step?.explorer || step?.explorerButton) && <VisualDA04 step={step as ExplorerStep} busy={busy} send={command} />}
    {step && !step.explorer && !step.explorerButton && !/^(visual|human|safety)-/.test(step.phase) && <section className="discovery-step" aria-label={phases[step.phase]}>
      <h3>{step.title || phases[step.phase]}</h3>
      {(step.phase === 'learn' || step.phase === 'synthesis') && <div className="discovery-stage">
        {step.sceneId ? <Comparison scene={step.sceneId} changed={moving} /> : <div className={'discovery-props' + (moving ? ' moved' : '')} aria-hidden="true">
          <StationProp id={stage} /><b>{stage === 'ai-around-me' ? '⚽' : stage === 'responsible-ai' ? '💬' : '✦'}</b>
        </div>}
        {step.sceneId && <button className="secondary" type="button" aria-pressed={moving}
          onClick={() => setMoving(old => !old)}>جرّب الحركة</button>}
      </div>}
      {lines.length > 0 && (step.phase === 'learn'
        ? <p className="discovery-dialogue" aria-live="polite">{branch?.possibleOutcomeAr || lines[dialogue]}</p>
        : <div className="discovery-dialogue">{lines.map((line, index) => <p key={index}>{line}</p>)}</div>)}
      {step.branches && <div className="discovery-options">
        {step.branches.map(option => <button key={option.id} aria-pressed={branch?.id === option.id}
          onClick={() => setBranch(option)}>{option.choiceAr}</button>)}
        {branch && lines[1] && <p>{lines[1]}</p>}
      </div>}
      {step.options && <div className="discovery-options">
        {step.reason && <strong>ليه اخترت كذا؟</strong>}
        {step.options.map(option => <button disabled={busy} key={option.id}
          onClick={() => void command('answer', option.id)}>{option.label}</button>)}
      </div>}
      {step.phase === 'learn' && <button className="primary" disabled={busy} onClick={() => {
        if (!step.branches && dialogue < lines.length - 1) setDialogue(index => index + 1);
        else void command('next');
      }}>كمّل مع لَبِنة</button>}
    </section>}
  </section>;
}
