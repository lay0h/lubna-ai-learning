import { PracticeSupport } from './practice-support';
import { LessonProgress } from './lesson-progress';
import type { MicroCommand } from './micro-activity';
import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { mountDiscoverAI } from './upstream/discover-ai-ui.js';
import { createColourLabScreen } from './upstream/t06/screens/colour-lab.js';
import { createPixelDiscoveryScreen } from './upstream/t06/screens/pixel-discovery.js';
import { createResolutionExplorer } from './upstream/t06/screens/resolution.js';
import { createRocketCanvas } from './upstream/t06/sample-image.js';

export const protocolVersion = 1;
export type Answer = string | [number, number, number];
type Item = { id: string; prompt: string; target?: [number, number, number]; options?: Option[]; hintCount: number };
type Option = { id: string; label: string };
type Scene = { id: string; activity?: string; dialogue?: string; prompt?: string };
type ItemState = { attempts: number; lastAnswer?: Answer; lastCorrect?: boolean; hints: string[] };

export type Progress = {
  release: string;
  scene: string;
  lesson: {
    adapter: string;
    activity: string;
    title: string;
    objective: string;
    note: string;
    instructions: string;
    scenes: Scene[];
    options?: Option[];
    tolerance?: number;
    items: Item[];
  };
  tried: string[];
  correct: string[];
  itemState: Record<string, ItemState>;
  activeItem?: string | null;
  mastery: boolean | null;
  activityCompleted: boolean;
  completed: boolean;
  evidenceKind: 'activity' | 'practice';
};
export type Feedback = { answer: Answer; correct: boolean; feedback: string; progress: Progress };
export type Hint = { hint: string; progress: Progress };
export type BridgeCommand =
  | { action: 'worlds' | 'exit' | 'close' | 'resume' | 'result' }
  | { action: 'start'; lesson: string }
  | { action: 'checkpoint'; scene: string }
  | { action: 'answer'; item: string; choice: Answer }
  | { action: 'hint'; item: string }
  | MicroCommand
  | { action: 'cv-catalog'; category: 'animals' | 'fruits' | 'sports-balls' }
  | { action: 'cv-preview'; assetId: string }
  | { action: 'cv-start'; payload: Record<string, unknown> }
  | { action: 'cv-poll' | 'cv-cancel' | 'cv-result'; runId: string }
  | { action: 'cv-compare'; payload: { v1_run_id: string; v2_run_id: string; change_type: 'class_balance' | 'data_quality_improvement'; rationale: string } };

export type AdapterContext = {
  initial: Progress;
  state: () => Progress;
  answer: (item: string, choice: Answer) => Promise<Feedback>;
  hint: (item: string) => Promise<string>;
  close: () => void;
  cue: (value: 'challenge' | 'encourage' | 'celebrate') => void;
};
export type ActivityAdapter = {
  mount(root: HTMLElement, context: AdapterContext): () => void;
};

const classification: ActivityAdapter = {
  mount(root, context) {
    const { initial, state, answer, hint, close } = context;
    const { lesson } = initial;
    const content = { version: initial.release, activities: [{
      activityId: lesson.activity, title: lesson.title, instructions: lesson.instructions,
      items: lesson.items.map(item => ({
        ...item, options: (item.options ?? lesson.options ?? []).map(({ id, label }) => ({ id, text: label })),
      })),
    }], examplesNote: lesson.note };
    mountDiscoverAI(root, {
      content,
      initialItems: Object.fromEntries(Object.entries(initial.itemState).map(([id, entry]) => [id, {
        ...entry, lastAnswer: typeof entry.lastAnswer === 'string' ? entry.lastAnswer : undefined,
        correct: initial.correct.includes(id),
      }])),
      storage: { get: () => null, set: () => {} },
      onResult: () => {},
      onExit: close,
      getOutcome: () => ({ score: state().correct.length, maxScore: lesson.items.length, meetsMastery: state().mastery }),
      onAttempt: async (item, choice) => ({ ...await answer(item, choice), answer: choice }),
      onHint: hint,
    });
    return () => root.replaceChildren();
  },
};

function rgb([r, g, b]: [number, number, number]) { return { r, g, b }; }

const colourLab: ActivityAdapter = {
  mount(root, context) {
    const { initial, answer, hint, close } = context;
    const { lesson } = initial;
    const targets = lesson.items.map(item => {
      if (!item.target) throw new Error('هدف اللون غير متاح.');
      return { id: item.id, name: item.prompt, target: rgb(item.target), hintCount: item.hintCount };
    });
    const evidence = { practice: Object.fromEntries(Object.entries(initial.itemState).map(([id, entry]) => [id, {
      attempts: entry.attempts, correct: initial.correct.includes(id),
      hintsUsed: entry.hints.length, hints: entry.hints,
      lastAnswer: Array.isArray(entry.lastAnswer) ? rgb(entry.lastAnswer) : undefined,
    }])) };
    const { node } = createColourLabScreen({
      lesson: { colourLab: { targets, note: 'نحن نخلط <b>ضوءًا</b> وليس ألوانًا مائية: الأحمر والأخضر معًا يعطيان أصفر على الشاشة!' } },
      screen: { dialogue: [
        'كل بكسل فيه ثلاثة أضواء صغيرة: <span class="r">أحمر</span> و<span class="g">أخضر</span> و<span class="b">أزرق</span>. كل ضوء من 0 (مطفأ) إلى 255 (أقوى ما يمكن).',
        lesson.instructions,
      ] },
      evidence,
      emit: () => {},
      adapter: {
        activeItem: initial.activeItem,
        answer: async (item, { r, g, b }) => ({ ...await answer(item, [r, g, b]), answer: { r, g, b } }),
        hint,
      },
    });
    const back = document.createElement('button');
    back.className = 'link';
    back.textContent = 'رجوع إلى المسار';
    back.onclick = close;
    const title = document.createElement('h1');
    title.textContent = lesson.title;
    title.tabIndex = -1;
    const explorer = document.createElement('details');
    explorer.className = 'pixel-explorer';
    const summary = document.createElement('summary');
    summary.textContent = 'استكشف البكسلات';
    const canvas = createRocketCanvas();
    const source = { canvas, image: canvas.getContext('2d')!.getImageData(0, 0, canvas.width, canvas.height) };
    const pixels = createPixelDiscoveryScreen({
      lesson: { pixelDiscovery: { zoomLevels: [1, 2, 4, 8] } },
      screen: { dialogue: ['كبّر الصورة واختر بكسلًا لترى أرقامه.'] },
      source,
    });
    const resolution = createResolutionExplorer({ levels: [4, 8, 16, 32, 64], source });
    explorer.append(summary, pixels.node, resolution.node);
    root.replaceChildren(back, title, explorer, node);
    title.focus();
    return () => {
      resolution.dispose();
      pixels.dispose();
      root.replaceChildren();
    };
  },
};

export const adapters: Readonly<Record<string, ActivityAdapter>> = Object.freeze({
  classification,
  rgb: colourLab,
});

export function ActivityHost({ initial, submit, reveal, close, cue, supplemental }: {
  initial: Progress;
  submit: AdapterContext['answer'];
  reveal: (item: string) => Promise<Hint>;
  close: AdapterContext['close'];
  cue: AdapterContext['cue'];
  supplemental?: ReactNode;
}) {
  const root = useRef<HTMLDivElement>(null);
  const [progress, setProgress] = useState(initial);
  const [error, setError] = useState('');
  useEffect(() => {
    const adapter = adapters[initial.lesson.adapter];
    const element = root.current;
    let active = true;
    let state = initial;
    if (!adapter || !element) {
      setError('هذا النشاط غير متاح في هذا الإصدار.');
      return;
    }
    const accept = (next: Progress) => {
      if (!active) throw new Error('تم إغلاق النشاط.');
      state = next;
      setProgress(next);
    };
    let unmount: (() => void) | undefined;
    try {
      unmount = adapter.mount(element, {
        initial, close, cue, state: () => state,
        answer: async (item, choice) => {
          const result = await submit(item, choice);
          const justCompleted = !state.activityCompleted && result.progress.activityCompleted;
          accept(result.progress);
          cue(justCompleted ? 'celebrate' : result.correct ? 'challenge' : 'encourage');
          return result;
        },
        hint: async item => {
          const result = await reveal(item);
          accept(result.progress);
          cue('encourage');
          return result.hint;
        },
      });
    } catch {
      setError('تعذّر فتح النشاط.');
    }
    return () => { active = false; unmount?.(); element.replaceChildren(); };
  }, [initial, submit, reveal, close, cue]);
  return <section className="activity">
    {error && <p className="notice" role="alert">{error} <button onClick={close}>رجوع</button></p>}
    {initial.evidenceKind === 'practice' && <LessonProgress
      label="تقدّم التدريب"
      current={progress.correct.length}
      total={initial.lesson.items.length}
    />}
    <div ref={root} />
    {initial.evidenceKind === 'practice' && <PracticeSupport objective={initial.lesson.objective} />}
    {initial.evidenceKind === 'practice' && progress.activityCompleted &&
      <p className="notice" role="status">أحسنت! أكملت تدريب خلط الألوان.</p>}
    {supplemental}
  </section>;
}
