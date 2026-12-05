type RGB = { r: number; g: number; b: number };
type Target = { id: string; name: string; target: RGB; hintCount: number };
type LocalState = { attempts: number; hintsUsed: number; correct: boolean; hints: string[]; lastAnswer?: RGB };

export function createColourLabScreen(options: {
  lesson: { colourLab: { targets: Target[]; note: string } };
  screen: { dialogue: string[] };
  evidence: { practice: Record<string, LocalState> };
  emit: () => void;
  adapter: {
    activeItem?: string | null;
    answer: (item: string, choice: RGB) => Promise<{ correct: boolean; answer: RGB; feedback: string }>;
    hint: (item: string) => Promise<string>;
  };
}): { node: HTMLElement };
