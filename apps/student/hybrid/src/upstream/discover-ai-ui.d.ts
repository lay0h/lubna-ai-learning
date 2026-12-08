export function mountDiscoverAI(root: HTMLElement, options: {
  content: unknown;
  onResult: () => void;
  onExit: () => void;
  showExit?: boolean;
  storage: { get: () => string | null; set: (serialized: string) => void };
  initialItems: Record<string, { attempts: number; correct: boolean; lastAnswer?: string; lastCorrect?: boolean; hints?: string[] }>;
  onHint?: (item: string) => Promise<string>;
  onAttempt: (item: string, choice: string) => Promise<{
    answer: string; correct: boolean; feedback: string;
  }>;
}): unknown;
