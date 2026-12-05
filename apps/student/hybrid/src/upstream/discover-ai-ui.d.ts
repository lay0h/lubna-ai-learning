export function mountDiscoverAI(root: HTMLElement, options: {
  content: unknown;
  onResult: () => void;
  onExit: () => void;
  storage: { get: () => string | null; set: (serialized: string) => void };
  initialItems: Record<string, { attempts: number; correct: boolean; lastAnswer?: string; lastCorrect?: boolean; hints?: string[] }>;
  onHint?: (item: string) => Promise<string>;
  getOutcome: () => { score: number; maxScore: number; meetsMastery: boolean | null };
  onAttempt: (item: string, choice: string) => Promise<{
    answer: string; correct: boolean; feedback: string;
  }>;
}): unknown;
