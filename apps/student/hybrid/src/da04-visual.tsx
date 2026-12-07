import { useState } from 'react';

export type ExplorerStep = {
  explorer?: boolean; explorerButton?: string; situation?: string; position?: string; confirm?: string;
  acknowledgment?: string | null; illustration?: { src: string; alt: string; pairedDevices: boolean };
  text: string | string[]; reason?: boolean; options?: { id: string; label: string }[];
};

function Choices({ step, busy, send }: {
  step: ExplorerStep; busy: boolean; send: (name: string, value?: string) => Promise<void>;
}) {
  const [selected, setSelected] = useState('');
  return <>
    {step.reason && <><p role="status">{step.acknowledgment}</p><h4>{step.text}</h4></>}
    <fieldset className="explorer-options">
      <legend>{step.reason ? 'اختر السبب' : 'اختر إجابتك'}</legend>
      {step.options?.map(option => <label key={option.id}>
        <input type="radio" name="explorer-choice" checked={selected === option.id} disabled={busy}
          onChange={() => setSelected(option.id)} />{option.label}
      </label>)}
    </fieldset>
    <button className="primary" disabled={busy || !selected} onClick={() => void send('answer', selected)}>
      {step.confirm}
    </button>
  </>;
}

export function VisualDA04({ step, busy, send }: {
  step: ExplorerStep; busy: boolean; send: (name: string, value?: string) => Promise<void>;
}) {
  const art = step.illustration;
  return <section className="da01-visual da04-visual">
    {step.explorerButton ? <>
      {Array.isArray(step.text) && step.text.map(line => <p className="da01-intro" key={line}>{line}</p>)}
      <button className="primary" disabled={busy} onClick={() => void send('next')}>{step.explorerButton}</button>
    </> : <>
      <p className="da01-count" aria-live="polite">{step.position}</p>
      <div className="explorer-card">
        {art && <figure className="explorer-image">
          <img className="da01-illustration" src={art.src} alt={art.alt} />
          {art.pairedDevices && <figcaption dir="ltr"><span>جهاز أ</span><span>جهاز ب</span></figcaption>}
        </figure>}
        <p>{step.situation}</p>
        <Choices key={step.position + ':' + Boolean(step.reason)} step={step} busy={busy} send={send} />
      </div>
    </>}
  </section>;
}
