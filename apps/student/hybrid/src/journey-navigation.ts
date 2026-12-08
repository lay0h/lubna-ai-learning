export type ChapterReward = { id: string; name: string; accessory: string; tint: string };
export type LessonNode = {
  id: string;
  title: string;
  state: string;
  playable?: boolean;
  presentation?: string;
  summary?: string;
  stage?: string;
  release?: string;
  omitFromSequence?: boolean;
  lastActive?: string;
  reward?: ChapterReward;
};
export type World = {
  id: string;
  title: string;
  lessons: LessonNode[];
  access?: 'open' | 'locked' | 'pending' | 'rejected' | 'unavailable';
};

export const worldLockLabels = {
  locked: 'مغلق',
  pending: 'بانتظار موافقة المعلم',
  rejected: 'لم يوافق المعلم',
  unavailable: 'الموافقة غير متاحة الآن',
};

const canOpen = (node: LessonNode) => node.playable === true &&
  ['current', 'available', 'completed'].includes(node.state);

export function resumeLesson(world: World) {
  if (world.access && world.access !== 'open') return undefined;
  const playable = world.lessons.filter(node => canOpen(node) && !node.omitFromSequence);
  const started = playable.filter(node => node.state === 'current');
  started.sort((a, b) => (b.lastActive ?? '').localeCompare(a.lastActive ?? ''));
  return started[0] ?? playable.find(node => node.state === 'available')
    ?? playable.at(-1);
}

export function followingLesson(world: World, index: number) {
  for (const node of world.lessons.slice(index + 1)) {
    if (node.state === 'completed' || node.omitFromSequence) continue;
    return canOpen(node) ? node : undefined;
  }
}

export function worldCompleted(world: World) {
  return world.lessons.length > 0 && world.lessons.every(node => node.state === 'completed');
}

export function activityCompleted(state: object) {
  return ('complete' in state && state.complete === true) ||
    ('completed' in state && state.completed === true) ||
    ('opened' in state && state.opened === true);
}
