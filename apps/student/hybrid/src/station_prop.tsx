import type { CSSProperties } from 'react';

const visuals: Record<string, readonly [shape: string, tint: string, detail: string]> = {
  'ai-around-me': ['device', '#9b84da', '#f8cc94'],
  'human-vs-ai': ['partners', '#7b85c7', '#fac0a8'],
  'responsible-ai': ['shield', '#8c79c5', '#a7e2cd'],
  'explorer-challenge': ['lens', '#b894ea', '#ffe29d'],
  'how-ai-sees': ['lens', '#6dc5d6', '#c8f6f2'],
  'how-ai-recognises': ['pixels', '#66bbd6', '#ffaec5'],
  'why-ai-makes-mistakes': ['device', '#82a5e4', '#ffcc9d'],
  'll-01': ['pencil', '#65bca8', '#fff0b9'],
  'patterns': ['shelf', '#6dc8ab', '#ffe1a2'],
  'context': ['book', '#66b9a5', '#fff4cd'],
  'prediction': ['speech', '#62bea8', '#d1f8db'],
  'll-transfer': ['case', '#7bbea5', '#ffdd97'],
  'underwater': ['lens', '#64bacc', '#c3edf1'],
  'space': ['orbit', '#9c86ce', '#ffd5a4'],
  'animal-museum': ['frame', '#d5a66b', '#faf0c4'],
  'science-lab': ['flask', '#88ba9d', '#ffdb98'],
  'secret-case': ['case', '#c99070', '#ffdda3'],
  't11v2-science': ['flask', '#88ba9d', '#ffdb98'],
  't11v2-visual': ['lens', '#64bacc', '#c3edf1'],
  't11v2-numbers': ['pixels', '#9b84da', '#f8cc94'],
  't11v2-secret': ['case', '#c99070', '#ffdda3'],
  'different-prompts': ['speech', '#cc8ec4', '#fee4f8'],
  'add-context': ['book', '#b48dcc', '#fff0cf'],
  'create-prompt': ['pencil', '#dc88ac', '#fbc27d'],
  'prompt-coach': ['device', '#c88abc', '#f6d19d'],
  'refine-compare': ['partners', '#bf86c5', '#ffcfb3'],
};

export function StationProp({ id }: { id: string }) {
  const visual = visuals[id];
  if (!visual) return null;
  const [shape, tint, detail] = visual;
  return <span className="station-prop" data-shape={shape}
    style={{ '--prop': tint, '--prop-detail': detail } as CSSProperties}>
    <i /><i /><i />
  </span>;
}
