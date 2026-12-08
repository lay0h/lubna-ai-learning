import { useState } from 'react';
import { supportSuggestion } from '../../../../ai/engagement/support-suggestion.mjs';

export function PracticeSupport({ objective }: { objective: string }) {
  const [request, setRequest] = useState<'hint' | 'break'>();
  const suggestion = supportSuggestion({ mode: 'practice', request });

  return <details className="notice practice-support">
    <summary>مساعدة أثناء التدريب</summary>
    <div className="practice-support-actions">
      <button type="button" onClick={() => setRequest('hint')}>راجع الفكرة</button>
      <button type="button" onClick={() => setRequest('break')}>استراحة قصيرة</button>
      <button type="button" onClick={() => setRequest(undefined)}>متابعة التدريب</button>
    </div>
    <div role="status">
      {suggestion && <p>{suggestion.text}</p>}
      {suggestion?.kind === 'hint' && <p>{objective}</p>}
    </div>
  </details>;
}
