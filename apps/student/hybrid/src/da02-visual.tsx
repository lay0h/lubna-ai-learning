import { useState } from 'react';

const imageRoot = '../../../../curriculum/drafts/da-02/short-visual/images/';
const images = import.meta.glob<string>(
  '../../../../curriculum/drafts/da-02/short-visual/images/*.webp',
  { eager: true, query: '?inline', import: 'default' },
);
const imageFiles: Record<string, string> = {
  '01': '01_hands_on_learning_meets_ai_data.webp',
  '02': '02_real_joy_and_robot_emotion_display.webp',
  '03': '03_who_can_recognize_the_cat.webp',
  '04': '04_ai_suggests_a_space_adventure.webp',
  '05': '05_ai_sorting_cards_by_category.webp',
  '06': '06_child_inventing_a_dream_toy_game.webp',
  '07': '07_imagination_meets_ai_suggestions.webp',
  '08': '08_a_caring_moment_on_the_cozy_rug.webp',
};

type Option = { id: string; label: string };
type Card = {
  id: string;
  image: string;
  title?: string;
  text: string;
  human?: string;
  ai?: string;
  options?: Option[];
};
export type HumanVisualStep = {
  comparisons?: Card[];
  interest?: string;
  example?: string;
  interestSource?: string;
  interestTrail?: string[];
  cards?: Card[];
  practiceResult?: { selected: string[]; matched: boolean; messages: string[] };
};

function Illustration({ name }: { name: string }) {
  const image = imageFiles[name] ?? name;
  return <img className="da01-illustration" alt="" src={images[imageRoot + image]} />;
}

export function VisualDA02({ step, busy, send }: {
  step: HumanVisualStep & { phase: string; text: string | string[]; image?: string | null; options?: Option[]; number?: number };
  busy: boolean;
  send: (command: string, value?: string) => Promise<void>;
}) {
  const [selected, setSelected] = useState<string[]>(step.practiceResult?.selected ?? []);
  const [retrying, setRetrying] = useState(false);
  const [changingInterest, setChangingInterest] = useState(!step.interest);
  const [reflection, setReflection] = useState<'changed-interest' | 'mind-reading'>();
  const result = retrying ? undefined : step.practiceResult;
  const advance = () => void send('next');
  return <section className="da01-visual da02-visual" data-section={step.phase}>
    {step.comparisons && <>
      <div className="da01-practice-grid da02-comparison-grid">
        {step.comparisons.map(card => <article key={card.id} className="da01-card da02-comparison-card">
          <Illustration name={card.image} />
          <h3>{card.title}</h3>
          <section aria-label="الإنسان">
            <strong>الإنسان</strong>
            <p>{card.human}</p>
          </section>
          <section aria-label="الذكاء الاصطناعي">
            <strong>الذكاء الاصطناعي</strong>
            <p>{card.ai}</p>
          </section>
        </article>)}
      </div>
      <button className="primary" disabled={busy} onClick={advance}>شوف كيف يتغيّر الاقتراح</button>
    </>}
    {step.phase === 'human-interests' && <>
      <h3>وش تحب؟</h3>
      {!step.interest && <Illustration name="04" />}
      {!step.interest && <div className="discovery-options da02-interests" role="group" aria-label="اختر اهتمامًا">
        {step.options?.map(option => <button key={option.id} aria-pressed={false}
          disabled={busy} onClick={() => void send('answer', option.id)}>{option.label}</button>)}
      </div>}
      {step.interest && <>
        <p className="da02-signal"><strong>الاهتمام اللي اخترته:</strong> {step.options?.find(option => option.id === step.interest)?.label}</p>
        {step.example && <div className="discovery-dialogue da02-recommendation" role="status">
          <p><strong>اقتراح لَبِنة:</strong> لأنك اخترت {step.options?.find(option => option.id === step.interest)?.label}، {step.example}</p>
        </div>}
        <p className="da02-simulation-note">هذا مثال مبسّط. التطبيقات الحقيقية ممكن تنتبه لأشياء ثانية شفتها أو أعجبتك؛ ما تقرأ أفكارك.</p>
        {!changingInterest && <button className="secondary" type="button" disabled={busy}
          onClick={() => setChangingInterest(true)}>جرّب اهتمام ثاني</button>}
        {changingInterest && <div className="discovery-options da02-interests" role="group" aria-label="جرّب اهتمامًا آخر">
          {step.options?.map(option => <button key={option.id} aria-pressed={step.interest === option.id}
            disabled={busy} onClick={() => void send('answer', option.id)}>{option.label}</button>)}
        </div>}
        {(step.interestTrail?.length ?? 0) > 1 && <fieldset className="da02-reflection">
          <legend>وش خلّى الاقتراح يتغيّر؟</legend>
          <div className="discovery-options">
            <button type="button" aria-pressed={reflection === 'changed-interest'}
              onClick={() => setReflection('changed-interest')}>لأني اخترت اهتمام ثاني</button>
            <button type="button" aria-pressed={reflection === 'mind-reading'}
              onClick={() => setReflection('mind-reading')}>لأن التطبيق عرف أفكاري</button>
          </div>
          {reflection && <p role="status">{reflection === 'changed-interest'
            ? 'صح! تغيّر الاقتراح لأن الاهتمام اللي اخترته تغيّر.'
            : 'مو بالضبط؛ التطبيق استخدم اهتمامك اللي اخترته، وما قرأ أفكارك.'}</p>}
        </fieldset>}
      </>}
      <button className="primary" disabled={busy || !step.interest} onClick={advance}>نجرب مع بعض</button>
    </>}
    {step.cards && <>
      <h3>نجرب مع بعض</h3><p>{step.text}</p>
      <div className="da01-practice-grid">
        {step.cards.map((card, i) => <article key={card.id} className="da01-card">
          <Illustration name={card.image} /><p>{card.text}</p>
          <div className="discovery-options" role="group" aria-label={card.text}>
            {card.options?.map(option => <button key={option.id} aria-pressed={selected[i] === option.id} disabled={busy}
              onClick={() => {
                setRetrying(true);
                setSelected(old => {
                  const next = [...old];
                  next[i] = option.id;
                  return next;
                });
              }}>{option.label}</button>)}
          </div>
        </article>)}
      </div>
      {result ? <div className="da01-feedback" role="status">
        <p>{result.matched ? 'أحسنت! فرّقت بين الأشخاص والبرنامج.' : 'قريب! جرّب تفكّر مين يسوي كل خطوة.'}</p>
        {result.messages.map(message => <p key={message}>{message}</p>)}
        {!result.matched && <button className="secondary" onClick={() => setRetrying(true)}>أجرّب مرة ثانية</button>}
        <button className="primary" disabled={busy} onClick={advance}>روح للتحدي</button>
      </div> : <button className="primary" disabled={busy || !step.cards.every((_, i) => selected[i])}
        onClick={() => void send('answer', selected.join(','))}>تأكد من اختياراتك</button>}
    </>}
    {step.number && <>
      <h3>التحدي</h3><p className="da01-count">السؤال {step.number} من ٤</p>
      {step.image && <Illustration name={step.image} />}
      <p>{step.text}</p>
      <div className="discovery-options">
        {step.options?.map(option => <button disabled={busy} key={option.id}
          onClick={() => void send('answer', option.id)}>{option.label}</button>)}
      </div>
    </>}
  </section>;
}
