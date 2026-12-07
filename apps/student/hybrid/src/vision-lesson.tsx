import { type ReactNode, useEffect, useRef, useState } from 'react';
import { type Answer, type Feedback, type Hint, type Progress } from './activity-adapter';
import { CompanionMessage } from './companion-message';
import { mountVisionScene, type VisionContent } from './vision-experiments';
import './upstream/t06/pixel-lab.css';
import './vision-lesson.css';

export type { VisionContent };

export function VisionLesson({ initial, avatar, submit, hint, checkpoint, close }: {
  initial: Progress;
  avatar: ReactNode;
  submit: (id: string, choice: Answer, resolution?: number) => Promise<Feedback>;
  hint: (id: string) => Promise<Hint>;
  checkpoint: (scene: string) => Promise<Progress>;
  close: () => void;
}) {
  const [progress, setProgress] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const root = useRef<HTMLDivElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const current = useRef(progress);
  const working = useRef(false);
  const vision = initial.vision!;
  const index = vision.screens.findIndex(scene => scene.id === progress.scene);
  const scene = vision.screens[index];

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

  async function go(next: number) {
    try {
      await action(async () => {
        for (let step = index; step !== next;) {
          step += Math.sign(next - index);
          save(await checkpoint(vision.screens[step].id));
        }
      });
    } catch (issue) { setError((issue as Error).message); }
  }

  useEffect(() => {
    const node = root.current!;
    heading.current?.focus({ preventScroll: true });
    let cancelled = false;
    let dispose: (() => void) | undefined;
    void mountVisionScene(node, vision, scene, current.current, {
      answer: (id: string, answer: Answer, resolution?: number) => action(async () => {
        const result = await submit(id, answer, resolution);
        save(result.progress);
        return { ...result, answer };
      }),
      hint: (id: string) => action(async () => {
        const result = await hint(id);
        save(result.progress);
        return result.hint;
      }),
      earned: () => current.current.skillCandidate === "pixel_vision",
      completed: () => current.current.completed,
    }, close, () => cancelled).then(cleanup => {
      if (cancelled) cleanup?.();
      else dispose = cleanup;
    }).catch(issue => { console.error("VI-01", issue.name, issue.message); if (!cancelled) setError('تعذّر فتح التجربة. ارجع إلى المسار وحاول مرة ثانية.'); });
    return () => { cancelled = true; dispose?.(); node.replaceChildren(); };
  }, [scene.id]);

  return <section className="pixel-lab vision-lesson" dir="rtl" lang="ar" aria-label={vision.title}>
    <header>
      <button className="secondary" onClick={close} disabled={busy}>رجوع إلى العالم</button>
      <ol className="vision-stepper" aria-label="خطوات الدرس">
        {vision.screens.map((step, i) => <li key={step.id}>
          <button type="button" aria-label={step.title} title={step.title} aria-current={i === index ? 'step' : undefined}
            disabled={busy || i > index + 1} onClick={() => void go(i)}>{i + 1}</button>
        </li>)}
      </ol>
      <h2 ref={heading} tabIndex={-1}>{scene.title}</h2>
    </header>
    <CompanionMessage scene={scene.id} message={scene.message} avatar={avatar} state={index > 2 ? 'prompt' : 'explain'} />
    {error && <p role="alert">{error}</p>}
    <div ref={root} />
    <nav className="pager" aria-label="التنقّل داخل الدرس">
      {index > 0 && <button className="secondary" disabled={busy} onClick={() => void go(index - 1)}>السابق</button>}
      {index < vision.screens.length - 1 && <button className="primary" disabled={busy} onClick={() => void go(index + 1)}>التالي</button>}
    </nav>
  </section>;
}
