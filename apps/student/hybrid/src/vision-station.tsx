import { type ReactNode, useEffect, useRef, useState } from 'react';
import type { Feedback, Progress } from './activity-adapter';
import { CompanionMessage } from './companion-message';
import { CVExperiment, type CVSend, type ExperimentEvidence } from './cv-experiment';
import { LessonChoices, LessonContinue, LessonIntro } from './lesson-flow';

export function VisionStation({ initial, avatar, send, submit, checkpoint, finish, previewNext }: {
  initial: Progress;
  avatar: ReactNode;
  send: CVSend;
  submit: (item: string, choice: string) => Promise<Feedback>;
  checkpoint: (scene: string, proof?: ExperimentEvidence) => Promise<Progress>;
  finish: () => void;
  previewNext?: () => void;
}) {
  const [state, setState] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const heading = useRef<HTMLHeadingElement>(null);
  const active = useRef(true);
  const lesson = state.lesson;
  const item = lesson.items.find(candidate => !state.tried.includes(candidate.id));
  const scene = lesson.scenes.find(entry => entry.id === state.scene);
  const lab = lesson.lab;
  const experimenting = !state.completed && state.scene === 'experiment' &&
    (lab === 'training' || lab === 'comparison');
  const message = state.completed ? lesson.closing : state.scene === 'challenge' ? item?.prompt : scene?.dialogue;
  useEffect(() => {
    active.current = true;
    return () => { active.current = false; };
  }, []);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, [state.scene, item?.id]);

  async function update(operation: () => Promise<Progress>) {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      const value = await operation();
      if (active.current) setState(value);
    } catch (issue) {
      if (active.current) setError((issue as Error).message);
    } finally {
      if (active.current) setBusy(false);
    }
  }

  return <article className="lesson-stack" aria-labelledby="visual-station-title">
    <h1 ref={heading} id="visual-station-title" tabIndex={-1} className="lesson-title">{lesson.title}</h1>
    {!experimenting && message && <CompanionMessage scene={state.scene} message={message} avatar={avatar}
      state={state.completed ? 'completion' : state.scene === 'challenge' ? 'prompt' : 'explain'} />}
    {error && <p className="notice" role="alert">{error}</p>}
    {state.completed && <LessonContinue onClick={finish}>كمّل الرحلة</LessonContinue>}
    {!state.completed && state.scene === 'intro' && <LessonIntro disabled={busy} started={false}
      start={() => void update(() => checkpoint(lesson.lab === 'mission' ? 'challenge' : 'experiment'))}>
      {lesson.cta}
    </LessonIntro>}
    {experimenting &&
      <CVExperiment experiment={lab} send={send} previewNext={previewNext} avatar={avatar}
        introduction={scene?.dialogue ?? ''}
        finish={proof => void update(() => checkpoint('challenge', proof))} />}
    {!state.completed && state.scene === 'challenge' && item?.options &&
      <LessonChoices key={item.id} label={item.prompt} options={item.options.map(option => ({ id: option.id, label: option.text }))}
        busy={busy} onAnswer={choice => void update(async () => (await submit(item.id, choice)).progress)} />}
  </article>;
}
