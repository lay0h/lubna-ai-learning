import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import type { Group } from 'three';
import { ActivityHost, protocolVersion } from './activity-adapter';
import type { Answer, BridgeCommand, Feedback, Hint, Progress } from './activity-adapter';
import fixture from '../../assets/learning_preview.json';
import wordmark from '../../assets/labna-wordmark.png';
import town from '../../assets/worlds/town.webp';
import vision from '../../assets/worlds/vision.webp';
import library from '../../assets/worlds/library.webp';
import detective from '../../assets/worlds/detective.webp';
import studio from '../../assets/worlds/studio.webp';
import { StationProp } from './station_prop';
import { MicroActivity, microSkills } from './micro-activity';
import { CVTrainingPanel } from './cv-training';
import { CompanionMessage } from './companion-message';
import './style.css';
import './journey-theme.css';

type Node = { id: string; title: string; state: string; playable?: boolean; reason?: string | null };
type World = { id: string; title: string; lessons: Node[] };
type Initial = { worlds: World[]; avatar: string; config: Record<string, unknown>; reduced: boolean; initialWorld?: string; cvAvailable?: boolean };
const art: Record<string, string> = {
  discover_ai: town, visual_intelligence: vision, language_lab: library,
  ai_detective: detective, prompt_lab: studio,
};
const stateLabels: Record<string, string> = {
  locked: 'مغلق', unfinished: 'قيد الإعداد', available: 'متاح', current: 'تابع رحلتك', completed: 'مكتمل',
};
const lockLabels: Record<string, string> = {
  PREREQUISITES_REQUIRED: 'أكمل التحديات السابقة أولًا',
  TEACHER_APPROVAL_REQUIRED: 'بانتظار موافقة المعلم',
};
const embedded = window.parent !== window;
let channel = '';
let port: MessagePort;
let nextRequest = 0;
const awaiting = new Map<number, (result: { value?: unknown; error?: string }) => void>();
const initial = new Promise<Initial>(resolve => {
  window.addEventListener('message', event => {
    if (event.source !== window.parent || typeof event.data !== 'string') return;
    try {
      const message = JSON.parse(event.data);
      if (message.type === 'init' && message.version === protocolVersion && !channel && typeof message.channel === 'string' && event.ports.length === 1) {
        channel = message.channel;
        port = event.ports[0];
        port.onmessage = ({ data }) => {
          try {
            const reply = JSON.parse(data);
            if (reply.type === 'response' && reply.version === protocolVersion && reply.channel === channel) awaiting.get(reply.id)?.(reply);
          } catch { /* unrelated message */ }
        };
        resolve(message.value);
      }
    } catch { /* unrelated message */ }
  });
});
function request<T>(command: BridgeCommand): Promise<T> {
  return new Promise((resolve, reject) => {
    const id = ++nextRequest;
    const timer = window.setTimeout(() => {
      awaiting.delete(id);
      reject(new Error('تعذّر الاتصال. حاول مرة أخرى.'));
    }, 15000);
    awaiting.set(id, result => {
      window.clearTimeout(timer);
      awaiting.delete(id);
      if (result.error) reject(new Error(result.error));
      else resolve(result.value as T);
    });
    port.postMessage(JSON.stringify({ channel, id, version: protocolVersion, ...command }));
  });
}

function Beacon({ active, turns }: { active: boolean; turns: number }) {
  const group = useRef<Group>(null);
  const invalidate = useThree(state => state.invalidate);
  const target = .4 + turns * Math.PI / 2;
  useEffect(invalidate, [target, invalidate]);
  useFrame((state, delta) => {
    if (group.current && active) {
      const difference = target - group.current.rotation.y;
      if (Math.abs(difference) < .01) group.current.rotation.y = target;
      else {
        group.current.rotation.y += difference * Math.max(.04, Math.min(delta * 6, .3));
        state.invalidate();
      }
    }
  });
  return <group ref={group} rotation={[.28, active ? .4 : target, .12]}>
    <mesh><torusGeometry args={[.66, .095, 12, 48]} /><meshStandardMaterial color="#bda1f3" metalness={.15} roughness={.3} /></mesh>
    <mesh rotation={[.9, .2, .3]}><octahedronGeometry args={[.34]} /><meshStandardMaterial color="#f6d49f" roughness={.38} /></mesh>
  </group>;
}

type CompanionCue = 'arrival' | 'rest' | 'world' | 'challenge' | 'encourage' | 'celebrate';
const companionPoses: Record<CompanionCue, { scene: string; action?: string }> = {
  arrival: { scene: 'side' },
  rest: { scene: 'steady' },
  world: { scene: 'steady', action: 'look' },
  challenge: { scene: 'steady', action: 'look' },
  encourage: { scene: 'steady', action: 'nod' },
  celebrate: { scene: 'steady', action: 'jump' },
};

function Companion({ data, cue }: { data: Initial; cue: { name: CompanionCue } }) {
  const frame = useRef<HTMLIFrameElement>(null);
  function pose() {
    frame.current?.contentWindow?.postMessage(JSON.stringify({
      ...data.config, ...companionPoses[cue.name], reducedMotion: data.reduced,
    }), '*');
  }
  useEffect(pose, [data, cue]);
  return data.avatar ? <iframe className={`companion ${cue.name === 'world' ? 'side' : ''}`} ref={frame} srcDoc={data.avatar} sandbox="allow-scripts"
    title="مجسّم لَبِنة" tabIndex={-1} onLoad={pose} /> : null;
}

function App({ data }: { data: Initial }) {
  const [worlds, setWorlds] = useState(data.worlds);
  const [world, setWorld] = useState<number | null>(() => {
    const index = data.worlds.findIndex(entry => entry.id === data.initialWorld);
    return index < 0 ? null : index;
  });
  const [progress, setProgress] = useState<Progress>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [microChoice, setMicroChoice] = useState('');
  const [cue, setCue] = useState<{ name: CompanionCue }>({ name: 'arrival' });
  const [turns, setTurns] = useState(0);
  const [visible, setVisible] = useState(!document.hidden);
  const [webgl] = useState(() => !!document.createElement('canvas').getContext('webgl2'));
  const heading = useRef<HTMLHeadingElement>(null);
  const currentWorld = useRef<HTMLButtonElement>(null);
  const hasFocusedCurrent = useRef(false);
  const journeyScroll = useRef(0);
  const currentWorldId = worlds.find(entry =>
    entry.lessons.some(node => node.state === 'current'),
  )?.id;
  const active = world === null ? null : worlds[world];
  const sceneIndex = progress?.lesson.scenes.findIndex(scene => scene.id === progress.scene) ?? -1;
  const scene = progress?.lesson.scenes[sceneIndex];
  const nextScene = progress?.lesson.scenes[sceneIndex + 1];
  const practicing = !!scene?.activity;
  const skills = active ? microSkills[active.id] : undefined;
  const microSkill = skills?.find(([id]) => id === microChoice)?.[0] ?? skills?.[0]?.[0];
  const activityCue = React.useCallback((value: 'challenge' | 'encourage' | 'celebrate') => {
    setCue({ name: value });
  }, []);
  useEffect(() => {
    const visibility = () => setVisible(!document.hidden);
    document.addEventListener('visibilitychange', visibility);
    return () => document.removeEventListener('visibilitychange', visibility);
  }, []);
  useEffect(() => {
    if (world === null && !hasFocusedCurrent.current && currentWorld.current) {
      hasFocusedCurrent.current = true;
      currentWorld.current.focus({ preventScroll: true });
      currentWorld.current.scrollIntoView({ block: 'nearest' });
    } else {
      window.scrollTo(0, world === null ? journeyScroll.current : 0);
      heading.current?.focus({ preventScroll: true });
    }
  }, [world, !!progress]);
  const close = React.useCallback(() => {
    setProgress(undefined);
    setCue({ name: 'rest' });
    if (embedded) {
      void request({ action: 'close' })
        .then(() => request<World[]>({ action: 'worlds' }))
        .then(setWorlds).catch(error => setError(error.message));
    }
  }, []);
  const back = React.useCallback(() => {
    if (progress) close();
    else if (active) { setWorld(null); setCue({ name: 'rest' }); }
    else if (embedded) void request({ action: 'exit' }).catch(error => setError(error.message));
  }, [active, close, progress]);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') back(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [back]);
  const answer = React.useCallback((item: string, choice: Answer) =>
    request<Feedback>({ action: 'answer', item, choice }), []);
  const hint = React.useCallback((item: string) => request<Hint>({ action: 'hint', item }), []);
  async function begin(node: Node) {
    if (busy || !embedded || !node.playable) return;
    setBusy(true);
    setError('');
    try {
      setProgress(await request<Progress>({ action: 'start', lesson: node.id }));
      setCue({ name: 'challenge' });
    } catch (error) { setError((error as Error).message); }
    finally { setBusy(false); }
  }
  async function checkpoint(id: string) {
    if (busy) return;
    setBusy(true);
    setError('');
    try { setProgress(await request<Progress>({ action: 'checkpoint', scene: id })); }
    catch (error) { setError((error as Error).message); }
    finally { setBusy(false); }
  }
  const supplemental = embedded && microSkill ? <>
    <label className="micro-skill-picker">اختر فكرة للمهمّة
      <select value={microSkill} onChange={event => setMicroChoice(event.target.value)}>
        {skills?.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
      </select>
    </label>
    <MicroActivity key={microSkill} skill={microSkill} send={request} cue={activityCue} />
  </> : null;
  const state = (node: Node) =>
    (node.state === 'locked' && node.reason ? lockLabels[node.reason] : undefined) ??
    stateLabels[node.state] ?? node.state;
  const introduction = scene && !practicing
    ? [scene.dialogue, scene.prompt].filter(Boolean).join(' ')
    : '';
  return <main data-world={world ?? 0} data-view={progress ? "lesson" : active ? "map" : "journey"} className={data.reduced ? 'reduce' : ''}>
    {!progress && <div className="atmosphere" aria-hidden="true"><i /><i /><i /></div>}
    <header className="bar">
      <img src={wordmark} alt="لَبِنة LABNA" />
      <div className="bar-actions">
        {(active || embedded) && !practicing && <button type="button" className="back" onClick={back}>رجوع</button>}
      </div>
    </header>
    <div className={progress ? 'experience lesson' : 'experience'}>
      {!practicing && <div className="intro">
        <h1 ref={heading} tabIndex={-1}>{progress ? progress.lesson.title : active?.title ?? 'رحلة لَبِنة'}</h1>
        {!active && <p>اختر عالمًا لاستكشاف تحدياته</p>}
      </div>}
      {error && <p className="notice" role="alert">{error}</p>}
      {!progress && !active && <ol className="trail" aria-label="عوالم لَبِنة">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M79 88 C76 75 24 86 26 70 S78 63 73 51 S14 50 25 35 S68 32 62 14" vectorEffect="non-scaling-stroke" /></svg>
        {worlds.map((entry, i) => {
          const complete = entry.lessons.filter(n => n.state === 'completed').length;
          const current = entry.lessons.find(n => n.state === 'current') ?? entry.lessons.find(n => n.state === 'available');
          const status = current ? stateLabels[current.state] : complete === entry.lessons.length ? 'مكتمل' : entry.lessons.some(n => n.state === 'unfinished') ? 'قيد الإعداد' : 'مغلق';
          return <li key={entry.id} data-island={i} data-state={current?.state ?? (complete === entry.lessons.length ? 'completed' : 'unfinished')}><button className="world-button" type="button" ref={entry.id === currentWorldId ? currentWorld : undefined} onClick={() => {
            journeyScroll.current = window.scrollY;
            setError('');
            setWorld(i);
            setCue({ name: 'world' });
          }}>
            <span className="diorama"><img src={art[entry.id]} alt="" draggable={false} />
              <span className="world-effect" aria-hidden="true">
                {i === 2 ? <><b>أ</b><b>ب</b><b>ت</b></> : <><i /><i /><i /></>}
              </span>
            </span>
            <span className="world-label">
              <strong>{entry.title}</strong>
              <small>{status} · {complete}/{entry.lessons.length}</small>
              {entry.lessons.length > 0 && <span className="world-progress" aria-hidden="true">
                <span style={{ width: `${100 * complete / entry.lessons.length}%` }} />
              </span>}
            </span>
          </button></li>;
        })}
      </ol>}
      {!progress && active && <section className="map" aria-label="مسار التحديات">
        {world === 0 && webgl && visible && <button type="button" className="beacon" aria-label="حرّك مجسّم الاكتشاف"
          onClick={() => { setTurns(value => value + 1); setCue({ name: 'world' }); }}>
          <Canvas aria-hidden="true" dpr={[1, 1.4]} frameloop="demand" camera={{ position: [0, 0, 3.5] }}>
            <ambientLight intensity={1.5} /><directionalLight position={[3, 5, 4]} intensity={2.1} /><Beacon key={data.reduced ? turns : 'spring'} active={!data.reduced} turns={turns} />
          </Canvas></button>}
        <ol className="steps">
          {active.lessons.map((node, index) => {
            const playable = node.playable && embedded;
            return <li key={node.id} data-state={node.state}>
              <button type="button" disabled={!playable || busy} onClick={() => void begin(node)}>
                <span className="station-art" aria-hidden="true"><StationProp id={node.id} /><span className="node">{node.state === 'completed' ? '✓' : index + 1}</span></span>
                <span><strong>{node.title}</strong><small>{state(node)}</small></span>
              </button>
            </li>;
          })}
        </ol>
        {active.id === 'visual_intelligence' && embedded && data.cvAvailable && <CVTrainingPanel send={request} cue={activityCue} />}
        {busy && <p role="status">جارٍ فتح التحدي…</p>}
      </section>}
      {progress && scene && !practicing && <section className="question story">
        <p>{progress.lesson.objective}</p>
        {introduction && <CompanionMessage scene={scene.id} message={introduction}
          avatar={<Companion data={data} cue={cue} />} />}
        {nextScene && <button disabled={busy} className="primary" onClick={() => void checkpoint(nextScene.id)}>ابدأ التحدي</button>}
      </section>}
      {progress && practicing && <ActivityHost key={progress.lesson.activity} initial={progress}
        submit={answer} reveal={hint} close={close} cue={activityCue} supplemental={supplemental} />}
      {!progress && active && !active.lessons.some(node => node.playable) && supplemental}
      {progress && practicing && nextScene && <button className="secondary" onClick={() => void checkpoint(nextScene.id)}>التالي</button>}
    </div>
    {!introduction && <Companion data={data} cue={cue} />}
  </main>;
}

const root = createRoot(document.getElementById('root')!);
if (embedded) {
  root.render(<p className="notice" role="status">جارٍ تحميل رحلة لَبِنة…</p>);
  void initial.then(data => root.render(<App data={data} />));
} else {
  const preview: Initial = {
    worlds: fixture.worlds, avatar: '', config: {},
    reduced: matchMedia('(prefers-reduced-motion: reduce)').matches,
  };
  root.render(<App data={preview} />);
  if (import.meta.env.DEV) {
    void fetch('/__labna_avatar').then(response => response.text())
      .then(avatar => root.render(<App data={{ ...preview, avatar }} />))
      .catch(() => { /* the map remains usable without the mascot */ });
  }
}
