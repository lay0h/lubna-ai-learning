import { useEffect, useRef, type ReactNode } from 'react';
import chatBadge from './collectibles/chat-badge.webp';
import datapad from './collectibles/datapad-book.webp';
import goggles from './collectibles/goggles.webp';
import statusBar from './collectibles/status-bar.webp';
import caddy from './collectibles/tool-caddy.webp';
import wristband from './collectibles/wristband.webp';
import './achievements.css';

export type Collectible = {
  id: string;
  name: string;
  world: string | null;
  earned: boolean;
};

export type Achievements = {
  completed: number;
  total: number;
  cubes: number;
  level: number;
  levelProgress: number;
  untilNextLevel: number;
  collectibles: Collectible[];
  worlds: { id: string; title: string; completed: number; total: number }[];
};

const images: Record<string, string> = {
  'chat-badge': chatBadge,
  'datapad-book': datapad,
  goggles,
  'status-bar': statusBar,
  'tool-caddy': caddy,
  wristband,
};

export function CollectibleArt({ item }: { item: Collectible }) {
  if (!images[item.id]) return null;
  return <img className="collectible-art" src={images[item.id]} alt="" draggable={false} />;
}

export function AchievementsPage({ summary, avatar }: { summary: Achievements; avatar: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    window.scrollTo(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, []);
  const earned = summary.collectibles.filter(item => item.earned).length;
  const remaining = summary.total - summary.completed;
  const worlds = new Map(summary.worlds.map(world => [world.id, world.title]));
  return <section className="achievements" aria-labelledby="achievements-heading">
    <h1 id="achievements-heading" ref={heading} tabIndex={-1}>إنجازاتي</h1>
    <div className="achievements-grid">
      <section className="achievement-level" aria-label="مستوى المستكشف">
        <div className="achievement-avatar" aria-hidden="true">{avatar}</div>
        <div>
          <p className="achievement-rank">المستكشف</p>
          <h2>المستوى {summary.level}</h2>
          <progress className="achievement-progress" max={1} value={summary.levelProgress} aria-label="التقدّم للمستوى التالي" />
          <p>{summary.untilNextLevel
            ? <>باقي <b>{summary.untilNextLevel}</b> من المحطات للمستوى التالي</>
            : remaining ? <>باقي <b>{remaining}</b> من المحطات لإكمال الرحلة</> : 'أكملت الرحلة!'}</p>
        </div>
      </section>
      <dl className="achievement-stats">
        <div className="achievement-cubes"><dt>مكعّب نور</dt><dd>{summary.cubes}</dd></div>
        <div><dt>محطات خلّصتها</dt><dd><bdi dir="ltr">{summary.completed}/{summary.total}</bdi></dd></div>
        <div><dt>قطع جمعتها</dt><dd><bdi dir="ltr">{earned}/{summary.collectibles.length}</bdi></dd></div>
      </dl>
      <section className="achievement-panel">
        <h2>مقتنيات المستكشف</h2>
        <ul className="collectible-grid">
          {summary.collectibles.map(item => <li key={item.id} data-earned={item.earned}>
            <CollectibleArt item={item} />
            <strong>{item.name}</strong>
            <small>{item.earned ? 'حصلت عليها' : item.world ? `خلّص محطات ${worlds.get(item.world)}` : 'خلّص العوالم الخمسة'}</small>
          </li>)}
        </ul>
      </section>
      <section className="achievement-panel achievement-worlds">
        <h2>رحلتي في العوالم</h2>
        <ul>
          {summary.worlds.map(world => <li key={world.id}>
            <strong>{world.title}</strong>
            <progress className="achievement-progress" max={world.total} value={world.completed} aria-label={world.title} />
            <bdi dir="ltr">{world.completed}/{world.total}</bdi>
          </li>)}
        </ul>
      </section>
    </div>
  </section>;
}
