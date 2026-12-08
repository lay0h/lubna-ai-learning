import { type ReactNode, useEffect, useRef, useState } from 'react';
import { type Answer, type Feedback, type Hint, type Progress } from './activity-adapter';
import { CompanionMessage } from './companion-message';
import { LessonProgress } from './lesson-progress';
import { LessonChoices, LessonContinue, LessonIntro } from './lesson-flow';
import { mountVisionScene, type VisionContent } from './vision-experiments';
import './upstream/t06/pixel-lab.css';
import './vision-lesson.css';

export type { VisionContent };

const opening = {
  'through-eyes': 'أنت تقدر تشوف الصور وتتعرف على الأشياء فيها، بس قد فكرت كيف أنا أشوفها؟ أنا أتعامل مع الصور بطريقة مختلفة عنك. ودّك تكتشف كيف؟',
  'pixel-discovery': 'بالنسبة لي، الصورة عبارة عن مربعات صغيرة اسمها بكسلات. جرّب تكبّر الصورة وشوف كيف تظهر لك!',
  'colour-lab': 'أمثّل الألوان بثلاث كميات: الأحمر والأخضر والأزرق. لما أغيّر كمية كل لون وأجمع الضوء مع بعض، تظهر ألوان مختلفة. جرّب بنفسك!',
  resolution: 'عدد البكسلات يأثر على تفاصيل الصورة. جرّب تغيّر عددها ولاحظ الفرق!',
  'skill-unlocked': 'خلّنا نفكّر في اللي شفناه عن البكسلات والألوان.',
};
const closing = 'الحين عرفنا إن الكمبيوتر يتعامل مع الصور على شكل أرقام تمثّل البكسلات وألوانها، ويستخدم الذكاء الاصطناعي هالمعلومات عشان يتعلم يتعرف على الأشياء!';

export function VisionLesson({ initial, avatar, submit, hint, checkpoint, onFinish }: {
  initial: Progress;
  avatar: ReactNode;
  submit: (id: string, choice: Answer, resolution?: number) => Promise<Feedback>;
  hint: (id: string) => Promise<Hint>;
  checkpoint: (scene: string) => Promise<Progress>;
  onFinish: () => void;
}) {
  const [progress, setProgress] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [started, setStarted] = useState(
    initial.scene !== initial.vision?.screens[0]?.id || initial.tried.length > 0,
  );
  const [comment, setComment] = useState<{ scene: string; text: string }>();
  const root = useRef<HTMLDivElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const current = useRef(progress);
  const finish = useRef(onFinish);
  finish.current = onFinish;
  const working = useRef(false);
  const vision = initial.vision!;
  const index = vision.screens.findIndex(scene => scene.id === progress.scene);
  const scene = vision.screens[index];
  const assessment = scene.id === 'skill-unlocked';
  const warmup = scene.id === 'through-eyes' ? progress.lesson.items.find(item => item.id === 'through-eyes-warmup') : undefined;
  const questions = assessment ? progress.lesson.items.filter(item => item.scene === scene.id) : [];
  const question = questions.find(item => !progress.tried.includes(item.id));

  async function action<T>(call: () => Promise<T>) {
    if (working.current) throw new Error('انتظر لحظة وحاول مرة ثانية.');
    working.current = true;
    setBusy(true);
    setError('');
    try { return await call(); }
    finally { working.current = false; setBusy(false); }
  }

  function save(next: Progress) {
    current.current = next;
    setProgress(next);
  }

  async function next() {
    try {
      await action(async () => save(await checkpoint(vision.screens[index + 1].id)));
    } catch (issue) { setError((issue as Error).message); }
  }

  useEffect(() => {
    const node = root.current;
    heading.current?.focus({ preventScroll: true });
    if (!node || !started || assessment) return;
    let cancelled = false;
    let dispose: (() => void) | undefined;
    void mountVisionScene(node, vision, scene, current.current, {
      answer: (id: string, answer: Answer, resolution?: number) => action(async () => {
        const result = await submit(id, answer, resolution);
        save(result.progress);
        if (result.feedback) setComment({ scene: scene.id, text: result.feedback });
        return { ...result, answer };
      }),
      hint: (id: string) => action(async () => {
        const result = await hint(id);
        save(result.progress);
        return result.hint;
      }),
      earned: () => current.current.skillCandidate === "pixel_vision",
      completed: () => current.current.completed,
    }, () => finish.current(), () => cancelled).then(cleanup => {
      if (cancelled) cleanup?.();
      else dispose = cleanup;
    }).catch(issue => { console.error("VI-01", issue.name, issue.message); if (!cancelled) setError('تعذّر فتح التجربة. ارجع إلى المسار وحاول مرة ثانية.'); });
    return () => { cancelled = true; dispose?.(); node.replaceChildren(); };
  }, [scene.id, started, assessment]);

  async function answerQuestion(id: string, choice: string) {
    try {
      await action(async () => {
        const result = await submit(id, choice);
        save(result.progress);
        if (warmup) save(await checkpoint(vision.screens[index + 1].id));
      });
    } catch (issue) { setError((issue as Error).message); }
  }

  const message = assessment && !question ? closing : started && comment?.scene === scene.id
    ? comment.text : opening[scene.id as keyof typeof opening] ?? scene.message;

  return <section className="pixel-lab vision-lesson" dir="rtl" lang="ar" aria-label={vision.title}>
    <LessonProgress current={index + 1} total={vision.screens.length} />
    <CompanionMessage scene={question?.id ?? scene.id} message={message} avatar={avatar}
      state={assessment && !question ? 'completion' : 'explain'} />
    <h2 ref={heading} className="lesson-title" tabIndex={-1}>{assessment ? 'وش اكتشفنا؟' : scene.id === 'resolution' ? 'تفاصيل الصورة' : scene.title}</h2>
    {error && <p role="alert">{error}</p>}
    {assessment && !question ? <LessonContinue onClick={onFinish} /> : <>
      <LessonIntro started={started} start={() => setStarted(true)}>ودّي أعرف!</LessonIntro>
      {started && (assessment ? question?.options && <section key={question.id} className="question">
        <h3 className="lesson-question">{question.prompt}</h3>
        <LessonChoices options={question.options.map(option => ({ id: option.id, label: option.text }))} busy={busy}
          onAnswer={choice => void answerQuestion(question.id, choice)} />
      </section> : <>
        <div ref={root} />
        {warmup?.options && !progress.tried.includes(warmup.id) ? <section className="question">
          <h3 className="lesson-question">{warmup.prompt}</h3>
          <LessonChoices options={warmup.options.map(option => ({ id: option.id, label: option.text }))} busy={busy}
            onAnswer={choice => void answerQuestion(warmup.id, choice)} />
        </section> : <LessonContinue disabled={busy} onClick={() => void next()} />}
      </>)}
    </>}
  </section>;
}
