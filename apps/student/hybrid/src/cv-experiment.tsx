import { type ReactNode, useContext, useEffect, useRef, useState } from 'react';
import type { CVCommand } from './activity-adapter';
import { CompanionMessage } from './companion-message';
import { LessonContinue, LessonPaused } from './lesson-flow';
import './cv-experiment.css';

export type ExperimentEvidence = { runId: string } | { comparisonId: string };
export type CVSend = <T>(command: CVCommand) => Promise<T>;
type Mode = 'balanced' | 'class_balance_experiment';
type Asset = { asset_id: string; sample_number: number };
type Group = { class_name: string; assets: Asset[] };
type Catalog = { category_id: string; manifest_sha256: string; classes: Group[]; images_per_class: number };
type Run = { run_id: string; category_id: string; selection_mode: Mode; progress: number; stage: string;
  status: 'queued' | 'running' | 'completed' | 'cancelled' | 'failed'; error?: { code: string } | null };
type Prediction = { asset_id: string; actual_label: string; predicted_label: string; correct: boolean };
type Result = { run_id: string; selected_asset_ids: string[]; training_class_counts: Record<string, number>; predictions: Prediction[]; metrics: {
  test: { accuracy: number; macro_f1: number; classification_report: Record<string, { recall?: number }> };
} };
type Comparison = { comparison_id: string; metrics: { accuracy?: { delta?: number | null; status: string } } };
type Selection = Record<string, string[]>;
type ImageReply = { media_type: string; base64: string };
type Availability =
  | { available: true; thumbnails: Record<string, string> }
  | { available: false; message: string };

const categories = [
  { id: 'animals', label: 'الحيوانات' },
  { id: 'fruits', label: 'الفواكه' },
  { id: 'sports-balls', label: 'الكرات الرياضية' },
];
const labels: Record<string, string> = {
  cat: 'قط', dog: 'كلب', horse: 'حصان', apple: 'تفاح', cherry: 'كرز', tomato: 'طماطم',
  baseball: 'بيسبول', basketball: 'كرة سلة', football: 'كرة قدم', 'soccer-ball': 'كرة قدم',
  tennis_ball: 'كرة تنس', volleyball: 'كرة طائرة',
};
const phases: Record<string, string> = {
  queued: 'ينتظر دوره', validating_dataset: 'يتأكد من الصور', loading_backbone: 'يجهّز التدريب',
  extracting_training_features: 'يقرأ صور التدريب', extracting_validation_features: 'يجهّز صور المراجعة',
  extracting_test_features: 'يجهّز الصور الجديدة للاختبار', fitting_classifier: 'يتعلّم يفرّق بين الأنواع',
  evaluating_validation: 'يراجع أداءه', evaluating_held_out_test: 'يختبر نفسه بصور جديدة',
};
const isRunning = (run: Run) => run.status === 'queued' || run.status === 'running';
const percentage = (value: number) => `${Math.round(value * 100)}٪`;
const toMessage = (error: unknown) => error instanceof Error ? error.message : 'تعذّر الاتصال. جرّب مرة ثانية.';
function fromRange(group: Group, count: number, baseline: readonly string[] = []) {
  const ids = group.assets.map(asset => asset.asset_id);
  const existing = ids.filter(id => baseline.includes(id));
  return [...existing, ...ids.filter(id => !baseline.includes(id))].slice(0, count);
}
function operationId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-');
}

function ExperimentImage({ send, assetId, runId, alt, onReady }: {
  send: CVSend; assetId: string; runId?: string; alt: string; onReady?: () => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const [source, setSource] = useState<string>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const node = root.current;
    if (!node) return;
    let mounted = true;
    const observer = new IntersectionObserver(entries => {
      if (!entries.some(entry => entry.isIntersecting)) return;
      observer.disconnect();
      const command: CVCommand = runId
        ? { action: 'cv', op: 'error-image', assetId, runId }
        : { action: 'cv', op: 'image', assetId };
      void send<ImageReply>(command).then(reply => {
        if (mounted && reply.media_type === 'image/jpeg' && /^[A-Za-z0-9+/=]+$/.test(reply.base64)) {
          setSource(`data:image/jpeg;base64,${reply.base64}`);
        } else if (mounted) setFailed(true);
      }).catch(() => { if (mounted) setFailed(true); });
    }, { rootMargin: '120px' });
    observer.observe(node);
    return () => { mounted = false; observer.disconnect(); };
  }, [assetId, runId, send]);
  return <div ref={root} className="cv-image">
    {source ? <img src={source} alt={alt} onLoad={onReady} onError={() => { setSource(undefined); setFailed(true); }} />
      : <span>{failed ? 'الصورة غير متاحة' : 'جارٍ التحميل…'}</span>}
  </div>;
}

function ModelResult({ result, title }: { result: Result; title: string }) {
  const score = result.metrics.test;
  const total = result.predictions.length;
  const correct = result.predictions.filter(entry => entry.correct).length;
  return <section className="cv-metrics">
    <h3>{title}</h3>
    <b className="cv-score" dir="auto">{total ? `${correct} من ${total}` : percentage(score.accuracy)}</b>
    <p>صور جديدة تعرّف عليها البرنامج بشكل صحيح</p>
    {Object.entries(result.training_class_counts).map(([name, count]) => <div key={name} className="cv-metric-row">
      <span>{labels[name] ?? name}</span>
      <progress value={score.classification_report[name]?.recall ?? 0} max={1}
        aria-label={`دقّة تعرّف البرنامج على ${labels[name] ?? name}`} />
      <small>تدرّب على {count}</small>
    </div>)}
  </section>;
}

export function CVExperiment({ experiment, send, finish, previewNext, avatar, introduction }: {
  experiment: 'training' | 'comparison'; send: CVSend; finish: (proof: ExperimentEvidence) => void;
  previewNext?: () => void;
  avatar: ReactNode;
  introduction: string;
}) {
  const [ready, setReady] = useState(false);
  const [runs, setRuns] = useState<Run[]>([]);
  const [run, setRun] = useState<Run>();
  const [catalog, setCatalog] = useState<Catalog>();
  const [chosen, setChosen] = useState<Selection>({});
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [first, setFirst] = useState<Result>();
  const [second, setSecond] = useState<Result>();
  const [comparison, setComparison] = useState<Comparison>();
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  const [unavailable, setUnavailable] = useState('');
  const [errorResumed, setErrorResumed] = useState(false);
  const [retry, setRetry] = useState(0);
  const operation = useRef<{ key: string; id: string } | undefined>(undefined);
  const [thumbnails, setThumbnails] = useState<Record<string, string>>({});
  const previousAlternative = useRef<Run | undefined>(undefined);
  const mounted = useRef(true);
  const comparing = experiment === 'comparison';
  const trainingTotal = Object.values(counts).reduce((total, value) => total + value, 0);
  const unequal = new Set(Object.values(counts)).size > 1;
  const pending = run && isRunning(run);
  const paused = useContext(LessonPaused);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => {
    let active = true;
    setError('');
    setUnavailable('');
    void (async () => {
      const status = await send<Availability>({ action: 'cv', op: 'status' });
      if (!active) return;
      if (!status.available) {
        setUnavailable(status.message);
        return;
      }
      const history = await send<{ runs: Run[] }>({ action: 'cv', op: 'history' });
      if (!active) return;
      setRuns(history.runs);
      setThumbnails(status.thumbnails);
      setReady(true);
      if (!comparing) setRun(history.runs.find(row => row.selection_mode === 'balanced'));
    })().catch(issue => { if (active) setError(toMessage(issue)); });
    return () => { active = false; };
  }, [comparing, retry, send]);

  useEffect(() => {
    if (paused || !run || !isRunning(run) || errorResumed) return;
    let active = true;
    const timer = window.setTimeout(() => {
      void send<Run>({ action: 'cv', op: 'poll', runId: run.run_id }).then(value => {
        if (active) setRun(value);
      }).catch(issue => { if (active) { setError(toMessage(issue)); setErrorResumed(true); } });
    }, 1000);
    return () => { active = false; window.clearTimeout(timer); };
  }, [errorResumed, paused, run, send]);

  useEffect(() => {
    if (paused || !run || run.status !== 'completed' || errorResumed) return;
    let active = true;
    void send<Result>({ action: 'cv', op: 'result', runId: run.run_id }).then(async result => {
      if (!active) return;
      if (run.selection_mode === 'balanced') {
        setFirst(result);
        if (previousAlternative.current) {
          setRun(previousAlternative.current);
          previousAlternative.current = undefined;
        }
      } else if (first) {
        setSecond(result);
        const pair = await send<Comparison>({ action: 'cv', op: 'compare', runId: first.run_id, alternative: result.run_id });
        if (active) setComparison(pair);
      }
    }).catch(issue => { if (active) { setError(toMessage(issue)); setErrorResumed(true); } });
    return () => { active = false; };
  }, [errorResumed, first?.run_id, paused, run, send]);

  async function action(task: () => Promise<void>) {
    if (working) return;
    setWorking(true); setError('');
    try { await task(); }
    catch (issue) { if (mounted.current) setError(toMessage(issue)); }
    finally { if (mounted.current) setWorking(false); }
  }

  function choose(category: string) {
    void action(async () => {
      const next = await send<Catalog>({ action: 'cv', op: 'catalog', category });
      if (!mounted.current) return;
      setCatalog(next);
      setChosen({});
      setCounts(Object.fromEntries(next.classes.map(group => [group.class_name, next.images_per_class])));
      setErrorResumed(false);
      if (comparing) {
        const baseline = runs.find(row => row.category_id === category && row.selection_mode === 'balanced' &&
          (isRunning(row) || row.status === 'completed'));
        if (baseline) {
          previousAlternative.current = runs.find(row => row.category_id === category &&
            row.selection_mode === 'class_balance_experiment' && (isRunning(row) || row.status === 'completed'));
          setRun(baseline);
        }
      }
    });
  }

  function train(mode: Mode) {
    if (!catalog) return;
    const assets = Object.values(mode === 'class_balance_experiment' ? Object.fromEntries(
      catalog.classes.map(group => [group.class_name, fromRange(group, counts[group.class_name], first?.selected_asset_ids)]),
    ) : comparing ? Object.fromEntries(
      catalog.classes.map(group => [group.class_name, fromRange(group, catalog.images_per_class)]),
    ) : chosen).flat();
    const key = JSON.stringify([catalog.manifest_sha256, catalog.category_id, mode, assets]);
    if (operation.current?.key !== key) operation.current = { key, id: operationId() };
    const id = operation.current.id;
    void action(async () => {
      const next = await send<Run>({ action: 'cv', op: 'train', category: catalog.category_id,
        manifest: catalog.manifest_sha256, assets, mode, operationId: id });
      if (!mounted.current) return;
      setRun(next);
      operation.current = undefined;
      setErrorResumed(false);
    });
  }

  function toggle(name: string, id: string) {
    setChosen(current => {
      const selected = current[name] ?? [];
      if (selected.includes(id)) return { ...current, [name]: selected.filter(item => item !== id) };
      if (selected.length === catalog?.images_per_class) return current;
      return { ...current, [name]: [...selected, id] };
    });
  }

  const errorExamples = (second ?? first)?.predictions.filter(entry => !entry.correct).slice(0, 6) ?? [];
  const showingResults = first && (!comparing || second && comparison);
  let dialogue = introduction;
  if (showingResults) {
    dialogue = comparing
      ? 'شوف وش تغيّر لما غيّرنا عدد الصور. اختبرنا النسختين بنفس الصور الجديدة.'
      : 'البرنامج اختبر نفسه على صور جديدة ما شافها قبل. هذي نتيجة البرنامج، مو درجتك.';
  } else if (pending) {
    dialogue = 'البرنامج يتعلّم من صور التدريب. بنختبره بعدين بصور ما شافها قبل.';
  } else if (catalog && comparing && first) {
    dialogue = 'غيّر عدد الصور لنوع واحد أو أكثر، وبنقارن النتيجتين.';
  } else if (catalog && !comparing) {
    dialogue = `اختر ${catalog.images_per_class} صور من كل نوع. جرّب تختار صور متنوعة.`;
  }
  return <section className="cv-experiment" aria-label={comparing ? 'تجربة توازن الصور' : 'اختيار صور التدريب'}>
    <CompanionMessage scene="experiment" message={dialogue} avatar={avatar}
      state={showingResults ? 'practice-feedback' : 'explain'} />
    {(error || unavailable) && <p role="alert" className="notice">{error || unavailable}</p>}
    {!ready && (error || unavailable ? <LessonContinue onClick={() => setRetry(value => value + 1)}>حاول مرة ثانية</LessonContinue>
      : <p role="status">جارٍ فتح المختبر…</p>)}
    {unavailable && previewNext && <LessonContinue onClick={previewNext}>تابع المحطة التالية في المعاينة</LessonContinue>}
    {ready && !catalog && !run && <div className="cv-categories">
      {categories.map(category => <button key={category.id} type="button" disabled={working}
        className="cv-category" onClick={() => choose(category.id)}>
        {thumbnails[category.id] && <ExperimentImage send={send} assetId={thumbnails[category.id]} alt="" />}
        {category.label}
      </button>)}
    </div>}
    {catalog && !comparing && !run && <div className="cv-surface">
      {catalog.classes.map(group => <section key={group.class_name} className="cv-class">
        <h3>{labels[group.class_name] ?? group.class_name}
          <span dir="ltr">{chosen[group.class_name]?.length ?? 0}/{catalog.images_per_class}</span>
        </h3>
        <div className="cv-selection">
          {group.assets.map(asset => {
            const selected = (chosen[group.class_name] ?? []).includes(asset.asset_id);
            const label = `${labels[group.class_name] ?? group.class_name} · صورة ${asset.sample_number}`;
            return <TrainingTile key={asset.asset_id} label={label} assetId={asset.asset_id}
              selected={selected} busy={working} toggle={() => toggle(group.class_name, asset.asset_id)} send={send} />;
          })}
        </div>
      </section>)}
      <LessonContinue disabled={working || catalog.classes.some(group => chosen[group.class_name]?.length !== catalog.images_per_class)}
        onClick={() => train('balanced')}>ابدأ التدريب</LessonContinue>
    </div>}
    {catalog && comparing && !pending && !second && !errorResumed && <div className="cv-surface">
      {!first ? <>
        <ModelCounts groups={catalog.classes} catalog={catalog} />
        <LessonContinue disabled={working} onClick={() => train('balanced')}>درّب بالأعداد المتساوية</LessonContinue>
      </> : <>
        <div className="cv-pair">
          <ModelCounts groups={catalog.classes} catalog={catalog} />
          <section className="cv-metrics">
            <h3>أعداد مختلفة</h3>
            {catalog.classes.map(group => <label key={group.class_name} className="cv-count">
              <span>{labels[group.class_name] ?? group.class_name}</span>
              <input type="number" min={1} max={group.assets.length} value={counts[group.class_name] ?? 1}
                disabled={working} onChange={event => setCounts(current => ({ ...current, [group.class_name]:
                  Math.min(group.assets.length, Math.max(1, Math.trunc(event.target.valueAsNumber) || 1)),
                }))} />
            </label>)}
          </section>
        </div>
        <LessonContinue disabled={working || !unequal || trainingTotal > 40}
          onClick={() => train('class_balance_experiment')}>درّب بالأعداد الجديدة</LessonContinue>
        {trainingTotal > 40 && <p role="status">اختر 40 صورة أو أقل.</p>}
      </>}
    </div>}
    {run && pending && <div className="cv-surface" aria-label="حالة التدريب">
      <p role="status">{phases[run.stage] ?? 'جارٍ التدريب…'}</p>
      <progress value={run.progress} max={100} aria-label="تقدّم التدريب" />
      <button type="button" className="secondary" disabled={working} onClick={() => void action(async () => {
        const value = await send<Run>({ action: 'cv', op: 'cancel', runId: run.run_id });
        if (mounted.current) setRun(value);
      })}>إلغاء التدريب</button>
    </div>}
    {run && ['cancelled', 'failed'].includes(run.status) && <div className="cv-surface">
      <p role="status">{run.status === 'cancelled' ? 'وقف التدريب.'
        : run.error?.code === 'MODEL_RUNTIME_UNAVAILABLE' ? 'بيئة تشغيل النموذج غير جاهزة الآن.'
          : 'التدريب ما اكتمل.'}</p>
      {!comparing && <LessonContinue onClick={() => { setRun(undefined); setCatalog(undefined); }}>اختر الصور مرة ثانية</LessonContinue>}
    </div>}
    {errorResumed && <LessonContinue onClick={() => { setError(''); setErrorResumed(false); }}>حاول استرجاع التدريب</LessonContinue>}
    {showingResults && <div className="cv-surface">
      <div className={second ? 'cv-pair' : undefined}>
        <ModelResult title={second ? 'أعداد متساوية' : 'نتيجة اختبار النموذج'} result={first} />
        {second && <ModelResult title="أعداد مختلفة" result={second} />}
      </div>
      {comparison && <p>{comparison.metrics.accuracy?.status === 'higher'
        ? 'النسخة الثانية تعرّفت على صور أكثر في هذي التجربة.'
        : comparison.metrics.accuracy?.status === 'lower'
          ? 'النسخة الثانية تعرّفت على صور أقل في هذي التجربة.'
          : comparison.metrics.accuracy?.status === 'unchanged'
            ? 'النسختان تعرّفتا على نفس العدد من الصور في هذي التجربة.'
            : 'ما توفر مقياس الدقّة لهذي المقارنة.'}
      </p>}
      {errorExamples.length > 0 && <>
        <h3>وين غلط البرنامج؟</h3>
        <div className="cv-errors">{errorExamples.map(item => <figure key={item.asset_id}>
          <ExperimentImage send={send} runId={(second ?? first).run_id} assetId={item.asset_id}
            alt={labels[item.actual_label] ?? item.actual_label} />
          <figcaption>قال: {labels[item.predicted_label] ?? item.predicted_label}
            <br />الصورة: {labels[item.actual_label] ?? item.actual_label}</figcaption>
        </figure>)}</div>
      </>}
      <LessonContinue disabled={working} onClick={() => finish(comparison
        ? { comparisonId: comparison.comparison_id } : { runId: first.run_id })}>روح للتحدّي</LessonContinue>
    </div>}
  </section>;
}

function ModelCounts({ groups, catalog }: { groups: Group[]; catalog: Catalog }) {
  return <section className="cv-metrics">
    <h3>أعداد متساوية</h3>
    {groups.map(group => <div key={group.class_name} className="cv-metric-row">
      <b>{labels[group.class_name] ?? group.class_name}</b>
      <span>{catalog.images_per_class} صور</span>
    </div>)}
  </section>;
}

function TrainingTile({ label, assetId, selected, busy, toggle, send }: {
  label: string; assetId: string; selected: boolean; busy: boolean; toggle: () => void; send: CVSend;
}) {
  const [loaded, setLoaded] = useState(false);
  return <button type="button" className="cv-tile" aria-label={label}
    aria-pressed={selected} disabled={busy || !loaded} onClick={toggle}>
    <ExperimentImage send={send} assetId={assetId} alt="" onReady={() => setLoaded(true)} />
    {selected && <span aria-hidden="true" className="cv-check">✓</span>}
  </button>;
}
