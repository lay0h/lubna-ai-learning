import { useEffect, useRef, type CSSProperties, type ReactNode } from 'react';
import { CollectibleArt, type Collectible } from './achievements';
import type { ChapterReward } from './journey-navigation';
import './journey-finish.css';

export type JourneyFinishState = {
  lessonId: string;
  title: string;
  number: number;
  worldComplete: boolean;
  reward?: ChapterReward;
  collectibles?: Collectible[];
  worldTitle?: string;
  next?: string;
};

export function JourneyFinish({ result, avatar, busy, onNext, onWear, onMap, onAchievements }: {
  result: JourneyFinishState;
  avatar: ReactNode;
  busy: boolean;
  onNext: () => void;
  onWear: (reward: ChapterReward) => void;
  onMap: () => void;
  onAchievements: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    window.scrollTo(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, []);
  if (result.collectibles?.length) return <section className="journey-finish world-celebration" data-reward="true">
    <div className="journey-party" aria-hidden="true"><i /><i /><i /><i /><i /><i /></div>
    <h1 ref={heading} tabIndex={-1}>خلّصت {result.worldTitle}!</h1>
    <ul className="celebration-collectibles" aria-label="القطع اللي كسبتها">
      {result.collectibles.map(item => <li key={item.id}>
        <CollectibleArt item={item} />
        <strong>{item.name}</strong>
      </li>)}
    </ul>
    <div className="journey-cheer">{avatar}</div>
    <div className="journey-finish-actions">
      <button type="button" className="primary" disabled={busy} onClick={onAchievements}>شوف إنجازاتي</button>
      <button type="button" className="secondary" disabled={busy} onClick={onMap}>كمّل الرحلة</button>
    </div>
  </section>;

  const reward = result.reward;
  const showReward = !!reward;
  const symbols: Record<string, string> = {
    'discovery-gem': '✦', 'pixel-prism': '▦', 'word-tablet': 'أ',
    'evidence-compass': '↗', 'ideas-capsule': '✧',
  };
  return <section className="journey-finish" data-reward={showReward}>
    {showReward && <div className="journey-party" aria-hidden="true"><i /><i /><i /><i /><i /><i /></div>}
    <h1 ref={heading} tabIndex={-1}>
      {showReward ? 'مكافأة جديدة!' : <>كفو عليك!<br />خلّصت الدرس {result.number}</>}
    </h1>
    {reward && <div className="journey-emblem" data-shape={reward.accessory} aria-hidden="true"
      style={{ '--reward-tint': reward.tint } as CSSProperties}><span>{symbols[reward.accessory]}</span></div>}
    <div className="journey-cheer">{avatar}</div>
    <div className="journey-result">
      <strong>{result.title}</strong>
      {showReward && <span>{reward.name}</span>}
      {result.worldComplete && <span>خلصت العالم!</span>}
    </div>
    {(result.next || showReward) && <div className="journey-finish-actions">
      {result.next && <button className="primary" disabled={busy} onClick={onNext}>الدرس اللي بعده</button>}
      {reward && <button className={result.next ? 'secondary' : 'primary'} disabled={busy} onClick={() => onWear(reward)}>
        جرّب {reward.name} على لَبِنة
      </button>}
    </div>}
  </section>;
}
