import { type ReactNode } from 'react';

import './companion-message.css';

export function CompanionMessage({ scene, message, messageId, avatar, state = 'explain' }: {
  scene: string;
  message: string;
  messageId?: string;
  avatar: ReactNode;
  state?: 'explain' | 'prompt' | 'practice-feedback' | 'completion';
}) {
  return <aside className="companion-message" data-scene={scene} data-state={state} dir="rtl">
    <div className="companion-message-avatar" aria-hidden="true">{avatar}</div>
    <p id={messageId} aria-live="polite" aria-atomic="true">{message}</p>
  </aside>;
}
