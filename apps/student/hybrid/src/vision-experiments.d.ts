import type { Answer, Feedback, Progress } from './activity-adapter';

export type VisionContent = {
  title: string;
  screens: { id: string; title: string; message: string; dialogue: string[] }[];
  explorationImage: string | null;
  challengeImage: string | null;
};

export function mountVisionScene(
  root: HTMLElement, vision: VisionContent, scene: VisionContent['screens'][number], progress: Progress,
  adapter: { answer: (item: string, answer: Answer, resolution?: number) => Promise<Feedback>;
    hint: (item: string) => Promise<string>; earned: () => boolean; completed: () => boolean },
  close: () => void, cancelled: () => boolean,
): Promise<(() => void) | undefined>;
