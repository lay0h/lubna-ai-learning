import { useEffect, useRef, useState } from 'react';
import type { MicroCommand } from './micro-activity';
import { PracticeSupport } from './practice-support';
import { mountDiscoverAI } from './upstream/discover-ai-ui.js';
import { createColourLabScreen } from './upstream/t06/screens/colour-lab.js';
import { createPixelDiscoveryScreen } from './upstream/t06/screens/pixel-discovery.js';
import { createResolutionExplorer } from './upstream/t06/screens/resolution.js';
import { createRocketCanvas } from './upstream/t06/sample-image.js';

export const protocolVersion = 1;
export type Answer = string | [number, number, number];
type Item = { id: string; prompt: string; target?: [number, number, number]; hintCount: number; scene?: string; options?: { id: string; text: string }[]; response?: string };
type Option = { id: string; label: string };
type Scene = { id: string; activity?: string; dialogue?: string; prompt?: string };
type ItemState = { attempts: number; lastAnswer?: Answer; lastCorrect?: boolean; lastResolution?: number; hints: string[] };

export type Progress = {
  release: string;
  skillCandidate?: string | null;
  vision?: import("./vision-lesson").VisionContent;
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
    lab?: 'training' | 'comparison' | 'mission';
    cta?: string;
    closing?: string;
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
export type PromptLabOption = { id: string; label?: string; prompt?: string };
export type PromptLabState = {
  experience: 'prompt-lab-v2'; curriculumVersion: string; reviewStatus: 'draft'; worldId: string;
  stage: string; lessonId: string; activityId: string; title: string; intro: string; closing: string;
  entryBubbles: string[]; entryCta?: string | null; closingBubbles: string[]; celebration?: string | null;
  replyLabel: string; revision: number; index: number; total: number; complete: boolean; mastery: null;
  evidenceMode: string; rawTextPersisted: false; current: {
    id: string; goal: string; prompt?: string; task?: string; question?: string; options?: PromptLabOption[];
    parts?: { id: string; label: string; options: PromptLabOption[] }[]; joinOrder?: string[];
    revealed?: Record<string, string>; beforeReply?: string | null; afterReply?: string | null;
    improvedPrompt?: string | null; selectedCorrect?: boolean; selectedOption?: string | null;
    solved?: boolean; answered?: boolean; selection?: Record<string, string> | null; reply?: string | null; lastCorrect?: boolean | null;
    sendLabel?: string; revealCta?: string; retryLabel?: string; sendCta?: string; maxChars?: number;
    practiceSubmissions?: number; hintCount?: number; textSubmitted?: boolean; justificationSaved?: boolean;
    justificationOptions?: PromptLabOption[]; comparisonQuestion?: string; gradingStatus?: string;
  } | null;
  feedback?: { kind: 'correct' | 'retry'; message: string } | null;
  shownReply?: { optionId: string; text: string };
  hint?: string; hintCount: number;
};
export type PromptLabCommand = 'start' | 'resume' | 'reveal' | 'answer' | 'resend' | 'send' | 'next' | 'hint' | 'practice-step' | 'lock-independent' | 'justification' | 'complete';
export type PromptLabData = { item?: string; value?: string; selections?: Record<string, string>; criteria?: string[] };
export type CVCommand =
  | { action: 'cv'; op: 'status' | 'history' }
  | { action: 'cv'; op: 'catalog'; category: string }
  | { action: 'cv'; op: 'image'; assetId: string }
  | { action: 'cv'; op: 'error-image'; runId: string; assetId: string }
  | { action: 'cv'; op: 'poll' | 'result' | 'cancel'; runId: string }
  | { action: 'cv'; op: 'train'; category: string; manifest: string;
      assets: string[]; mode: 'balanced' | 'class_balance_experiment'; operationId: string }
  | { action: 'cv'; op: 'compare'; runId: string; alternative: string };
export type BridgeCommand =
  | CVCommand
  | MicroCommand
  | { action: 'discovery' | 'discovery-student' | 'language-student'; stage: string; command: string; value?: string; interests?: string[] }
  | { action: 'detective-v2'; stage: string; command: string; value?: string }
  | ({ action: 'prompt-lab-v2'; stage: string; command: PromptLabCommand } & PromptLabData)
  | { action: 'worlds' | 'journey' | 'exit' | 'close' | 'resume' | 'result' }
  | { action: 'adaptive-recommendation'; lesson: string }
  | { action: 'wardrobe'; reward?: string }
  | { action: 'tutor-question'; question: string; world?: string; turn_id?: string }
  | { action: 'start'; lesson: string }
  | { action: 'checkpoint'; scene: string; runId?: string; comparisonId?: string }
  | { action: 'answer'; item: string; choice: Answer; resolution?: number }
  | { action: 'hint'; item: string };

export type AdapterContext = {
  initial: Progress;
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
    const { initial, answer, hint, close } = context;
    const { lesson } = initial;
    const content = { version: initial.release, activities: [{
      activityId: lesson.activity, title: lesson.title, instructions: lesson.instructions,
      items: lesson.items.map(item => ({
        ...item,
        options: (item.options ?? lesson.options ?? []).map(option => ({
          id: option.id, text: 'text' in option ? option.text : option.label,
        })),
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
      showExit: false,
      onAttempt: async (item, choice) => ({ ...await answer(item, choice), answer: choice }),
      onHint: hint,
    });
    return () => root.replaceChildren();
  },
};

function rgb([r, g, b]: [number, number, number]) { return { r, g, b }; }

const colourLab: ActivityAdapter = {
  mount(root, context) {
    const { initial, answer, hint } = context;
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
    root.replaceChildren(title, explorer, node);
    title.focus();
    return () => {
      resolution.cleanup();
      pixels.cleanup();
      root.replaceChildren();
    };
  },
};

export const adapters: Readonly<Record<string, ActivityAdapter>> = Object.freeze({
  classification,
  rgb: colourLab,
});

export function ActivityHost({ initial, submit, reveal, close, cue }: {
  initial: Progress;
  submit: AdapterContext['answer'];
  reveal: (item: string) => Promise<Hint>;
  close: AdapterContext['close'];
  cue: AdapterContext['cue'];
}) {
  const root = useRef<HTMLDivElement>(null);
  const [completed, setCompleted] = useState(initial.activityCompleted);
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
      setCompleted(next.activityCompleted);
    };
    let unmount: (() => void) | undefined;
    try {
      unmount = adapter.mount(element, {
        initial, close, cue,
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
    {error && <p className="notice" role="alert">{error}</p>}
    <div ref={root} />
    {initial.lesson.adapter === 'rgb' && initial.evidenceKind === 'practice' &&
      <PracticeSupport objective={initial.lesson.objective} />}
    {initial.evidenceKind === 'practice' && completed &&
      <p className="notice" role="status">أحسنت! أكملت تدريب خلط الألوان.</p>}
  </section>;
}
