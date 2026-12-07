import { useEffect, useMemo, useRef, useState } from 'react';
import type { BridgeCommand } from './activity-adapter';
import { MicroActivity } from './micro-activity';

type Category = 'animals' | 'fruits' | 'sports-balls';
type Asset = { asset_id: string; sample_number: number };
type Catalog = {
  dataset_id: string;
  dataset_version: string;
  manifest_sha256: string;
  category_id: Category;
  images_per_class: number;
  max_images_per_class: number;
  preview_available?: boolean;
  classes: { class_name: string; available_count: number; assets: Asset[] }[];
};
type Run = {
  run_id: string;
  status: 'queued' | 'running' | 'completed' | 'cancelled' | 'failed';
  stage: string;
  progress: number;
  selected_count: number;
  selection_mode: 'balanced' | 'class_balance_experiment';
  model_id?: string | null;
  metrics?: Record<string, unknown> | null;
  error?: { code?: string } | null;
};
type Result = {
  run_id: string;
  dataset_id: string;
  dataset_version: string;
  manifest_sha256: string;
  category_id: Category;
  selection_mode: 'balanced' | 'class_balance_experiment';
  training_class_counts: Record<string, number>;
  selected_asset_ids: string[];
  split_hashes: Record<string, string>;
  model_config: Record<string, unknown>;
  preprocessing: Record<string, unknown>;
  model_id?: string | null;
  metrics: {
    test?: {
      accuracy?: number;
      macro_f1?: number;
      confusion_matrix?: number[][];
    };
  };
  predictions?: {
    asset_id: string;
    actual_label: string;
    predicted_label: string;
    confidence: number;
    correct: boolean;
  }[];
  test_split_sha256?: string;
  test_evaluated?: boolean;
  student_mastery_emitted?: boolean;
};
type SavedRun = { run_id: string; category: Category; selection_mode: 'balanced' | 'class_balance_experiment'; training_class_counts: Record<string, number>; model_id?: string | null; accuracy?: number; macro_f1?: number; test_split_sha256?: string };
type Comparison = { comparable: boolean; comparison_reasons: string[]; metrics: Record<string, { v1: number | null; v2: number | null; delta: number | null; status: string }>; training_data_change: { added_asset_ids: string[]; removed_asset_ids: string[]; v1_class_counts: Record<string, number>; v2_class_counts: Record<string, number>; change_type: string } };
type Send = <T>(command: BridgeCommand) => Promise<T>;

const categoryLabels: Record<Category, string> = {
  animals: 'الحيوانات',
  fruits: 'الفواكه',
  'sports-balls': 'الكرات الرياضية',
};
const classLabels: Record<string, string> = {
  apple: 'تفاح', cherry: 'كرز', tomato: 'طماطم',
  cat: 'قط', dog: 'كلب', horse: 'حصان',
  basketball: 'كرة سلة', football: 'كرة قدم',
  tennis_ball: 'كرة تنس', volleyball: 'كرة طائرة',
};
const stageLabels: Record<string, string> = {
  queued: 'في قائمة الانتظار',
  validating_dataset: 'التحقق من بيانات التدريب',
  loading_backbone: 'تحميل نموذج الرؤية الأساسي',
  extracting_training_features: 'استخراج خصائص صور التدريب',
  extracting_validation_features: 'استخراج خصائص صور التحقق',
  extracting_test_features: 'استخراج خصائص صور الاختبار',
  fitting_classifier: 'تدريب المصنّف',
  evaluating_validation: 'تقييم مجموعة التحقق',
  evaluating_held_out_test: 'تقييم الصور المحجوبة للاختبار',
  // Retain aliases for older worker versions during a rolling deployment.
  loading_data: 'تحميل بيانات التدريب',
  extracting_features: 'استخراج خصائص الصور',
  fitting: 'تدريب النموذج',
  completed: 'اكتمل التدريب',
  cancelled: 'أُلغي التدريب',
  failed: 'تعذّر إكمال التدريب',
};

function percent(value?: number) {
  return typeof value === 'number' && Number.isFinite(value)
    ? `${(value * 100).toFixed(1)}٪`
    : '—';
}
function errorLabel(error: unknown) {
  const code = (error as { message?: string })?.message ?? '';
  if (code.includes('CV_STORAGE_NOT_CONFIGURED')) return 'بيئة بيانات T05 غير متصلة بالخادم بعد.';
  if (code.includes('CV_DATASET_UNAVAILABLE')) return 'تعذّر قراءة نسخة بيانات T05 على الخادم.';
  if (code.includes('CV_DATASET_INVALID')) return 'اختيارات العينات لا تطابق بيانات التدريب المعتمدة.';
  if (code.includes('CV_TRAINING_QUEUE_FULL')) return 'هناك عمليتا تدريب نشطتان. انتظري قليلًا ثم أعيدي المحاولة.';
  if (code.includes('CV_SERVICE_UNAVAILABLE')) return 'خدمة التدريب غير متاحة حاليًا.';
  return 'تعذّر تنفيذ الطلب. تحققي من الاتصال ثم حاولي مجددًا.';
}

export function CVTrainingPanel({ send, cue }: { send: Send; cue: (value: 'challenge' | 'encourage' | 'celebrate') => void }) {
  const [opened, setOpened] = useState(false);
  const [category, setCategory] = useState<Category>('animals');
  const [selectionMode, setSelectionMode] = useState<'balanced' | 'class_balance_experiment'>('balanced');
  const [assessmentSkill, setAssessmentSkill] = useState<'t13-label-quality' | 't13-prediction-errors'>('t13-label-quality');
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [selected, setSelected] = useState<Record<string, string[]>>({});
  const [run, setRun] = useState<Run | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingResult, setLoadingResult] = useState(false);
  const resultRequested = useRef(false);
  const [error, setError] = useState('');
  const [preview, setPreview] = useState<{ assetId: string; label: string; src: string } | null>(null);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [completedRuns, setCompletedRuns] = useState<SavedRun[]>([]);
  const [compareV1, setCompareV1] = useState('');
  const [compareV2, setCompareV2] = useState('');
  const [changeRationale, setChangeRationale] = useState('');
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [comparing, setComparing] = useState(false);

  useEffect(() => {
    if (!opened) return;
    let active = true;
    setLoading(true);
    setError('');
    setCatalog(null);
    setPreview(null);
    setSelected({});
    setRun(null);
    setResult(null);
    resultRequested.current = false;
    void send({ action: 'cv-catalog', category })
      .then(value => { if (active) setCatalog(value as Catalog); })
      .catch(value => { if (active) setError(errorLabel(value)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [category, send, opened]);

  useEffect(() => {
    if (!run || (run.status !== 'queued' && run.status !== 'running')) return;
    let active = true;
    const timer = window.setTimeout(() => {
      void send({ action: 'cv-poll', runId: run.run_id })
        .then(value => { if (active) setRun(value as Run); })
        .catch(value => { if (active) setError(errorLabel(value)); });
    }, 1800);
    return () => { active = false; window.clearTimeout(timer); };
  }, [run, send]);

  useEffect(() => {
    if (!run || run.status !== 'completed' || result || resultRequested.current) return;
    let active = true;
    setLoadingResult(true);
    resultRequested.current = true;
    void send({ action: 'cv-result', runId: run.run_id })
      .then(value => { if (active) setResult(value as Result); })
      .catch(value => { if (active) setError(errorLabel(value)); })
      .finally(() => { if (active) setLoadingResult(false); });
    return () => { active = false; };
  }, [run, result, send]);

  useEffect(() => {
    if (!result || !run || run.status !== 'completed') return;
    setCompletedRuns(current => current.some(item => item.run_id === result.run_id)
      ? current
      : [...current, {
          run_id: result.run_id,
          category: result.category_id,
          model_id: result.model_id,
          selection_mode: result.selection_mode,
          training_class_counts: result.training_class_counts ?? {},
          accuracy: result.metrics?.test?.accuracy,
          macro_f1: result.metrics?.test?.macro_f1,
          test_split_sha256: result.test_split_sha256,
        }].slice(-8));
  }, [result, run]);

  useEffect(() => {
    if (completedRuns.length < 2) return;
    setCompareV1(completedRuns[completedRuns.length - 2].run_id);
    setCompareV2(completedRuns[completedRuns.length - 1].run_id);
  }, [completedRuns.length]);

  const totalSelected = useMemo(
    () => Object.values(selected).reduce((sum, ids) => sum + ids.length, 0),
    [selected],
  );
  const classCounts = useMemo(() => Object.fromEntries(
    (catalog?.classes ?? []).map(group => [group.class_name, selected[group.class_name]?.length ?? 0]),
  ), [catalog, selected]);
  const validSelection = !!catalog && catalog.classes.length >= 2 &&
    totalSelected <= 40 &&
    (selectionMode === 'balanced'
      ? catalog.classes.every(group => (selected[group.class_name]?.length ?? 0) === catalog.images_per_class)
      : catalog.classes.every(group => (selected[group.class_name]?.length ?? 0) >= 1 &&
          (selected[group.class_name]?.length ?? 0) <= catalog.max_images_per_class) &&
        new Set(Object.values(classCounts)).size > 1);

  function toggle(className: string, assetId: string) {
    setSelected(current => {
      const ids = current[className] ?? [];
      if (ids.includes(assetId)) {
        return { ...current, [className]: ids.filter(id => id !== assetId) };
      }
      const limit = selectionMode === 'balanced'
        ? (catalog?.images_per_class ?? 10)
        : (catalog?.max_images_per_class ?? 20);
      const currentTotal = Object.values(current).reduce((sum, values) => sum + values.length, 0);
      if (ids.length >= limit || currentTotal >= 40) return current;
      return { ...current, [className]: [...ids, assetId] };
    });
  }

  async function showPreview(asset: Asset, label: string) {
    if (previewBusy || loading || !catalog?.preview_available) return;
    setPreviewBusy(true);
    setPreview(null);
    setError('');
    try {
      const data = await send<{ asset_id: string; media_type: string; base64: string }>({
        action: 'cv-preview', assetId: asset.asset_id,
      });
      if (data.asset_id !== asset.asset_id || data.media_type !== 'image/jpeg' ||
          typeof data.base64 !== 'string' || data.base64.length > 2800000 ||
          !/^[A-Za-z0-9+/]+={0,2}$/.test(data.base64)) throw new Error('Invalid preview');
      setPreview({ assetId: asset.asset_id, label: label + ' - عينة ' + asset.sample_number,
        src: 'data:image/jpeg;base64,' + data.base64 });
    } catch (value) {
      setError(errorLabel(value));
    } finally {
      setPreviewBusy(false);
    }
  }

  async function start() {
    if (!catalog || !validSelection || loading) return;
    setLoading(true);
    setError('');
    setRun(null);
    setResult(null);
    resultRequested.current = false;
    try {
      const selectedAssetIds = catalog.classes.flatMap(group => selected[group.class_name] ?? []);
      const created = await send({
        action: 'cv-start',
        payload: {
          dataset_id: catalog.dataset_id,
          dataset_version: catalog.dataset_version,
          manifest_sha256: catalog.manifest_sha256,
          category_id: category,
          selection_mode: selectionMode,
          selected_asset_ids: selectedAssetIds,
        },
      }) as Run;
      setRun(created);
    } catch (value) {
      setError(errorLabel(value));
    } finally {
      setLoading(false);
    }
  }

  async function compare() {
    if (!compareV1 || !compareV2 || compareV1 === compareV2 || changeRationale.trim().length < 8 || comparing) return;
    setComparing(true);
    setError('');
    setComparison(null);
    try {
      const first = completedRuns.find(item => item.run_id === compareV1);
      const second = completedRuns.find(item => item.run_id === compareV2);
      const changeType = first && second && first.selection_mode !== second.selection_mode
        ? 'class_balance' as const
        : 'data_quality_improvement' as const;
      const value = await send<Comparison>({
        action: 'cv-compare',
        payload: {
          v1_run_id: compareV1,
          v2_run_id: compareV2,
          change_type: changeType,
          rationale: changeRationale.trim(),
        },
      });
      setComparison(value);
    } catch (value) {
      setError(errorLabel(value));
    } finally {
      setComparing(false);
    }
  }

  async function cancel() {
    if (!run) return;
    setLoading(true);
    setError('');
    try {
      setRun(await send({ action: 'cv-cancel', runId: run.run_id }) as Run);
    } catch (value) {
      setError(errorLabel(value));
    } finally {
      setLoading(false);
    }
  }

  const testMetrics = result?.metrics?.test;
  const mistakes = (result?.predictions ?? []).filter(item => !item.correct).slice(0, 5);

  return <section className="cv-training" aria-labelledby="cv-training-title">
    <h2 id="cv-training-title">مختبر تدريب نموذج الصور</h2>
    <button type="button" aria-expanded={opened} disabled={previewBusy || loading} onClick={() => setOpened(value => !value)}>
      {opened ? 'إغلاق المختبر' : 'فتح مختبر تدريب الصور'}
    </button>
    {opened && <>
    <p className="cv-muted">اختاري عينات التدريب. في الوضع المتوازن اختاري 10 من كل فئة؛ وفي تجربة عدم التوازن اختاري أعدادًا مختلفة. تبقى مجموعتا التحقق والاختبار ثابتتين.</p>
    <label>
      وضع اختيار البيانات
      {' '}
      <select value={selectionMode} disabled={loading || previewBusy || !!run}
        onChange={event => { setSelectionMode(event.target.value as typeof selectionMode); setSelected({}); setComparison(null); }}>
        <option value="balanced">تدريب متوازن (10 من كل فئة)</option>
        <option value="class_balance_experiment">تجربة عدم توازن الفئات</option>
      </select>
    </label>
    <label>
      مجموعة الصور
      {' '}
      <select value={category} disabled={loading || previewBusy || (!!run && (run.status === 'queued' || run.status === 'running'))}
        onChange={event => setCategory(event.target.value as Category)}>
        {Object.entries(categoryLabels).map(([value, label]) =>
          <option key={value} value={value}>{label}</option>)}
      </select>
    </label>

    {loading && !catalog && <p role="status">جارٍ تحميل قائمة العينات…</p>}
    {catalog && !run && <>
      <p className="cv-muted">إجمالي العينات المختارة: {totalSelected}. {selectionMode === 'balanced' ? 'المطلوب 10 من كل فئة.' : 'اختاري من 1 إلى 20 صورة لكل فئة، وبحد أقصى 40 صورة إجمالًا، مع اختلاف العدد بين فئتين على الأقل.'}</p>
      <div className="cv-classes">
        {catalog.classes.map(group => <section className="cv-class" key={group.class_name}
          aria-label={classLabels[group.class_name] ?? group.class_name}>
          <h3>{classLabels[group.class_name] ?? group.class_name}
            {' '}({selected[group.class_name]?.length ?? 0}/{selectionMode === 'balanced' ? catalog.images_per_class : catalog.max_images_per_class})</h3>
          <div className="cv-samples">
            {group.assets.map(asset => {
              const checked = (selected[group.class_name] ?? []).includes(asset.asset_id);
              return <div className="cv-sample-card" key={asset.asset_id}><label className="cv-sample">
                <input type="checkbox" checked={checked}
                  disabled={!checked && ((selected[group.class_name]?.length ?? 0) >= (selectionMode === 'balanced' ? catalog.images_per_class : catalog.max_images_per_class) || totalSelected >= 40)}
                  onChange={() => toggle(group.class_name, asset.asset_id)} />
                <span>عينة {asset.sample_number}</span>
              </label>
              {catalog.preview_available && <button type="button" disabled={previewBusy || loading}
                aria-label={'معاينة ' + (classLabels[group.class_name] ?? group.class_name) + ' - عينة ' + asset.sample_number}
                onClick={() => void showPreview(asset, classLabels[group.class_name] ?? group.class_name)}>معاينة</button>}
              </div>;
            })}
          </div>
        </section>)}
      </div>
      {catalog.preview_available ? <>
        <p className="cv-muted">معاينة داخلية لصور التدريب فقط.</p>
        {previewBusy && <p role="status">جارٍ تحميل الصورة…</p>}
        {preview && <figure className="cv-preview"><img src={preview.src} alt={preview.label} />
          <figcaption>{preview.label}</figcaption></figure>}
      </> : <p className="cv-muted">معاينة الصور غير مفعلة في هذه البيئة.</p>}
      <div className="cv-actions">
        <button className="primary" type="button" disabled={!validSelection || loading || previewBusy} onClick={() => void start()}>
          ابدئي التدريب
        </button>
        <button type="button" disabled={totalSelected === 0 || loading} onClick={() => setSelected({})}>
          مسح الاختيارات
        </button>
      </div>
    </>}

    {run && <>
      <p role="status">حالة التدريب: {stageLabels[run.stage] ?? stageLabels[run.status] ?? run.stage}</p>
      <div className="cv-progress" role="progressbar" aria-label="تقدم التدريب"
        aria-valuemin={0} aria-valuemax={100} aria-valuenow={run.progress}>
        <span style={{ width: `${run.progress}%` }} />
      </div>
      <p className="cv-muted">{run.progress}% · {run.selected_count} عينة تدريب</p>
      {(run.status === 'queued' || run.status === 'running') &&
        <button type="button" disabled={loading} onClick={() => void cancel()}>إلغاء التدريب</button>}
      {run.status === 'failed' && <p role="alert">تعذّر التدريب ({run.error?.code ?? 'UNKNOWN'}).</p>}
      {run.status === 'cancelled' && <p role="status">تم إلغاء التدريب.</p>}
      {(run.status === 'failed' || run.status === 'cancelled') && <button type="button"
        onClick={() => { setRun(null); setResult(null); resultRequested.current = false; setSelected({}); }}>
        بدء محاولة جديدة
      </button>}
      {loadingResult && <p role="status">جارٍ تحميل نتائج الاختبار…</p>}
      {result && <>
        <div className="cv-result">
          <h3>نتائج النموذج على صور الاختبار المحجوبة</h3>
          <div className="cv-metrics">
            <div><small>الدقة</small><strong>{percent(testMetrics?.accuracy)}</strong></div>
            <div><small>Macro F1</small><strong>{percent(testMetrics?.macro_f1)}</strong></div>
            <div><small>صور الاختبار</small><strong>{result.predictions?.length ?? 0}</strong></div>
          </div>
          <p className="cv-muted">هذه مقاييس للنموذج وليست تقييمًا لمستوى الطالبة.</p>
          <p className="cv-muted">معرّف النموذج: <code>{run.model_id ?? '—'}</code></p>
          <p className="cv-muted">بصمة مجموعة الاختبار الثابتة: <code>{result.test_split_sha256 ?? '—'}</code></p>
          {mistakes.length > 0 && <div>
            <h3>أمثلة على أخطاء النموذج</h3>
            <ul>{mistakes.map(item => <li key={item.asset_id}>
              توقّع {classLabels[item.predicted_label] ?? item.predicted_label} بدلًا من {classLabels[item.actual_label] ?? item.actual_label}
              {' '}({percent(item.confidence)})
            </li>)}</ul>
          </div>}
        </div>
        {completedRuns.length >= 2 && <section className="cv-assessment" aria-labelledby="cv-comparison-title">
          <h3 id="cv-comparison-title">قارني نسختين من النموذج</h3>
          <p className="cv-muted">أنشئي تدريبًا جديدًا بعد تغيير عينات التدريب، ثم قارني النسختين. تُقارن النتائج فقط إذا تطابقت بيانات التحقق والاختبار وإعدادات التقييم.</p>
          <label>النسخة الأولى
            <select value={compareV1} onChange={event => { setCompareV1(event.target.value); setComparison(null); }}>
              {completedRuns.map(item => <option key={item.run_id} value={item.run_id}>{item.run_id.slice(0, 8)} · {item.category}</option>)}
            </select>
          </label>
          <label>النسخة الثانية
            <select value={compareV2} onChange={event => { setCompareV2(event.target.value); setComparison(null); }}>
              {completedRuns.map(item => <option key={item.run_id} value={item.run_id}>{item.run_id.slice(0, 8)} · {item.category}</option>)}
            </select>
          </label>
          <label>ما التغيير الذي أجريته على بيانات التدريب؟
            <textarea value={changeRationale} maxLength={500} rows={3}
              onChange={event => setChangeRationale(event.target.value)}
              placeholder="مثال: استبدلت عينات متشابهة بعينات تدريب مختلفة من الفئة نفسها." />
          </label>
          <p className="cv-muted">تُحدد المقارنة نوع التغيير من إعدادات التدريب المحفوظة: تغيير أعداد الفئات أو استبدال عينات مع بقاء الأعداد ثابتة.</p>
          <button type="button" disabled={comparing || !compareV1 || !compareV2 || compareV1 === compareV2 || changeRationale.trim().length < 8}
            onClick={() => void compare()}>{comparing ? "جارٍ إعداد المقارنة…" : "قارن النسختين"}</button>
          {comparison && <div role="status">
            <strong>{comparison.comparable ? "المقارنة قابلة للمقارنة" : "النسختان غير قابلتين للمقارنة"}</strong>
            {comparison.comparable ? <ul>
              {Object.entries(comparison.metrics).map(([key, metric]) =>
                <li key={key}>{key}: {metric.delta === null ? "القياس غير متاح" : (metric.delta * 100).toFixed(1) + " نقطة مئوية (" + metric.status + ")"}</li>)}
            </ul> : <p className="cv-muted">لم نعرض فرقًا في الأداء لأن إعدادات التقييم أو بصمات مجموعات التحقق والاختبار مختلفة.</p>}
            <p className="cv-muted">عينات أضيفت: {comparison.training_data_change.added_asset_ids.length} · عينات أزيلت: {comparison.training_data_change.removed_asset_ids.length}</p>
          </div>}
        </section>}
        <section className="cv-assessment" aria-labelledby="cv-assessment-title">
          <h3 id="cv-assessment-title">اختبري فهمك بمهمّة جديدة</h3>
          <p className="cv-muted">نتيجة النموذج لا تقيس تعلّمك. اختاري تحديًا مستقلًا؛ إجابتك وحدها هي دليل التعلّم الذي يسجله T15 ويراجعه T13.</p>
          <div className="cv-actions" role="group" aria-label="نوع التحدي">
            <button type="button" aria-pressed={assessmentSkill === 't13-label-quality'}
              onClick={() => setAssessmentSkill('t13-label-quality')}>تسميات الصور</button>
            <button type="button" aria-pressed={assessmentSkill === 't13-prediction-errors'}
              onClick={() => setAssessmentSkill('t13-prediction-errors')}>أخطاء التوقع</button>
          </div>
          <MicroActivity key={`${run.run_id}-${assessmentSkill}`} skill={assessmentSkill} send={send} cue={cue} />
        </section>
        <div className="cv-actions">
          <button type="button" onClick={() => { setRun(null); setResult(null); resultRequested.current = false; setSelected({}); }}>
            تجربة تدريب جديدة
          </button>
        </div>
      </>}
    </>}
    {error && <p role="alert">{error}</p>}
    </>}
  </section>;
}
