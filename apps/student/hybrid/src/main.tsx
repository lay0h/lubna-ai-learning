import { LanguageLesson, type LanguageState } from './language-lesson';
import { LanguageLibrary, type LibraryState } from './language-library';
import { LanguageContext, type ContextState } from './language-context';
import { LanguageReply, type ReplyState } from './language-reply';
import { LanguageFinal, LanguageJourneyEntry, type FinalState, type JourneyState } from './language-final';
import { VisionLesson } from './vision-lesson';
import { VisionStation } from './vision-station';
import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import type { Group } from 'three';
import { ActivityHost, protocolVersion } from './activity-adapter';
import type { Answer, BridgeCommand, Feedback, Hint, Progress, PromptLabCommand, PromptLabData, PromptLabState } from './activity-adapter';
import fixture from '../../assets/learning_preview.json';
import wordmark from '../../assets/labina-logo-transparent.png';
import town from '../../assets/worlds/town.webp';
import vision from '../../assets/worlds/vision.webp';
import library from '../../assets/worlds/library.webp';
import detective from '../../assets/worlds/detective.webp';
import studio from '../../assets/worlds/studio.webp';
import { StationProp } from './station_prop';
import { DiscoveryPreview, discoveryStages } from './discovery-preview';
import { CompanionMessage } from './companion-message';
import { LessonProgress } from './lesson-progress';
import { LessonContinue, LessonIntro, LessonPaused } from './lesson-flow';
import type { DiscoveryState } from './discovery-preview';
import { DetectiveV2 } from './detective-v2';
import type { DetectiveState } from './detective-v2';
import { PromptLabV2 } from './prompt-lab-v2';
import { activityCompleted, followingLesson, resumeLesson, worldCompleted, worldLockLabels } from './journey-navigation';
import type { ChapterReward, LessonNode as Node, World } from './journey-navigation';
import { JourneyFinish, type JourneyFinishState } from './journey-finish';
import { AchievementsPage, type Achievements } from './achievements';
import { AskLabna, type TutorReply } from './ask-labna';
import { MicroActivity, microSkills } from './micro-activity';
import { EngagementSupportOverlay } from './engagement/overlay';
import { useEngagement, type CameraCommand, type CameraEvent } from './engagement/use-engagement';
import './style.css';
import './prototype-theme.css';
import './lesson-presentation.css';

type Initial = { worlds: World[]; achievements?: Achievements; avatar: string; config: Record<string, unknown>; reduced: boolean; initialWorld?: string; discoveryPreview?: boolean; fullJourneyPreview?: boolean; wardrobe?: boolean; tutorPreview?: boolean; tutorResearchRequired?: boolean; studentName?: string; engagementResearch?: boolean; microAvailable?: boolean };
type JourneySnapshot = { worlds: World[]; achievements?: Achievements };
type AdaptiveRecommendation = { skill_id: string; action: string; message_ar: string };
const art: Record<string, string> = {
  discover_ai: town, visual_intelligence: vision, language_lab: library,
  ai_detective: detective, prompt_lab: studio,
};
const stateLabels: Record<string, string> = {
  locked: 'مغلق', unfinished: 'قيد الإعداد', available: 'متاح', current: 'تابع رحلتك', completed: 'مكتمل',
};
const embedded = window.parent !== window;
let channel = '';
let port: MessagePort;
let nextRequest = 0;
const awaiting = new Map<number, (result: { value?: unknown; error?: string }) => void>();
const cameraEvents = new EventTarget();
function sendCamera(action: CameraCommand) {
  port?.postMessage(JSON.stringify({ type: 'engagement-camera', channel, version: protocolVersion, action }));
}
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
            if (reply.version !== protocolVersion || reply.channel !== channel) return;
            if (reply.type === 'response') awaiting.get(reply.id)?.(reply);
            if (reply.type === 'engagement-camera-state' &&
              ['active', 'permission-denied', 'unavailable', 'revoked', 'trigger'].includes(reply.event)) {
              cameraEvents.dispatchEvent(new CustomEvent<CameraEvent>('camera', { detail: reply.event }));
            }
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
    }, command.action === 'tutor-question' ? 390_000 : 15_000);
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
    title="مجسّم لَبِنة" onLoad={pose} /> : null;
}

function App({ data }: { data: Initial }) {
  const [worlds, setWorlds] = useState(data.worlds);
  const [world, setWorld] = useState<number | null>(() => {
    const index = data.worlds.findIndex(entry => entry.id === data.initialWorld);
    return index < 0 ? null : index;
  });
  const [language, setLanguage] = useState<LanguageState | LibraryState | ContextState | ReplyState | FinalState>();
  const [journey, setJourney] = useState<JourneyState>();
  const [progress, setProgress] = useState<Progress>();
  const [discovery, setDiscovery] = useState<{ stage: string; state: DiscoveryState; preview: boolean }>();
  const [detective, setDetective] = useState<DetectiveState>();
  const [promptLab, setPromptLab] = useState<PromptLabState>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [readyToContinue, setReadyToContinue] = useState(false);
  const [unitFinished, setUnitFinished] = useState(false);
  const [finish, setFinish] = useState<JourneyFinishState>();
  const [rewardOverview, setRewardOverview] = useState(data.achievements);
  const [achievementsVisible, setAchievementsVisible] = useState(false);
  const [microSkill, setMicroSkill] = useState<string>();
  const [adaptive, setAdaptive] = useState<{ lesson: string; recommendation: AdaptiveRecommendation }>();
  const [contextualMicro, setContextualMicro] = useState(false);
  const openedLesson = useRef<Node | undefined>(undefined);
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
  const availableMicroWorlds = worlds.filter(entry => (!entry.access || entry.access === 'open') && microSkills[entry.id]);
  const developerRoadmap = !embedded || (data.discoveryPreview && !data.fullJourneyPreview);
  const roadmapMode = (entry: World | null) => developerRoadmap &&
    (!embedded || entry?.id !== 'visual_intelligence');
  const showRoadmap = roadmapMode(active);
  const sceneIndex = progress?.lesson.scenes.findIndex(scene => scene.id === progress.scene) ?? -1;
  const scene = progress?.lesson.scenes[sceneIndex];
  const nextScene = progress?.lesson.scenes[sceneIndex + 1];
  const practicing = !!scene?.activity;
  const genericLesson = progress && !progress.vision && !progress.lesson.lab ? progress : undefined;
  const playing = Boolean(progress || language || discovery || detective || promptLab || finish);
  const unitComplete = Boolean(progress?.completed ||
    [language, discovery?.state, detective, promptLab].some(value => value && activityCompleted(value)));
  const engagement = useEngagement({
    active: embedded && playing && !finish && !unitFinished && !unitComplete,
    visible, busy, researchCamera: data.engagementResearch === true, camera: sendCamera, cameraEvents,
  });
  const endEngagement = engagement.end;
  const openIndex = active?.lessons.findIndex(node => node.id === openedLesson.current?.id) ?? -1;
  const nextVisionPreview = data.fullJourneyPreview && active?.id === 'visual_intelligence' && openIndex >= 0
    ? followingLesson(active, openIndex) : undefined;
  const activityCue = React.useCallback((value: 'challenge' | 'encourage' | 'celebrate') => {
    setCue({ name: value });
  }, []);
  const completedLesson = finish?.lessonId;
  useEffect(() => {
    if (!embedded || !data.microAvailable || !completedLesson) return;
    let current = true;
    void request<{ recommendation: AdaptiveRecommendation | null }>({
      action: 'adaptive-recommendation', lesson: completedLesson,
    }).then(({ recommendation }) => {
      if (current) setAdaptive(recommendation ? { lesson: completedLesson, recommendation } : undefined);
    }).catch(() => {
      // Optional support must leave the normal lesson progression available.
      if (current) setAdaptive(undefined);
    });
    return () => { current = false; };
  }, [completedLesson, data.microAvailable]);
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
  }, [world, !!progress, achievementsVisible]);
  useEffect(() => {
    if (!embedded || active?.id !== 'language_lab') return;
    let current = true;
    void request<JourneyState>({ action: 'language-student', stage: 'journey', command: 'resume' })
      .then(value => { if (current) setJourney(value); })
      .catch(issue => { if (current) setError((issue as Error).message); });
    return () => { current = false; };
  }, [active?.id]);
  const clearLesson = React.useCallback(() => {
    endEngagement();
    openedLesson.current = undefined;
    setReadyToContinue(false);
    setUnitFinished(false);
    setFinish(undefined);
    setProgress(undefined);
    setDiscovery(undefined);
    setLanguage(undefined);
    setDetective(undefined);
    setPromptLab(undefined);
  }, [endEngagement]);
  const refreshJourney = React.useCallback(async (): Promise<JourneySnapshot> => {
    const snapshot = data.achievements
      ? await request<JourneySnapshot>({ action: 'journey' })
      : { worlds: await request<World[]>({ action: 'worlds' }) };
    setWorlds(snapshot.worlds);
    setRewardOverview(snapshot.achievements);
    return snapshot;
  }, [data.achievements]);
  const waitingOnMap = embedded && visible && !active && !playing && !busy &&
    !achievementsVisible && !microSkill && worlds.some(entry => entry.access === 'pending');
  useEffect(() => {
    if (!waitingOnMap) return;
    let stopped = false;
    let timer = window.setTimeout(check, 8_000);
    async function check() {
      try { await refreshJourney(); }
      catch { /* The next poll can recover from a temporary connection error. */ }
      if (!stopped) timer = window.setTimeout(check, 8_000);
    }
    return () => { stopped = true; window.clearTimeout(timer); };
  }, [waitingOnMap, refreshJourney]);
  const close = React.useCallback(() => {
    clearLesson();
    if (!showRoadmap) setWorld(null);
    setCue({ name: 'rest' });
    if (embedded) {
      void request({ action: 'close' })
        .then(refreshJourney).catch(error => setError(error.message));
    }
  }, [clearLesson, refreshJourney, showRoadmap]);
  const closeDiscovery = React.useCallback(() => {
    endEngagement();
    setDiscovery(undefined);
    void request<World[]>({ action: 'worlds' }).then(setWorlds).catch(ex => setError(ex.message));
  }, [endEngagement]);
  const back = React.useCallback(() => {
    if (busy) return;
    if (microSkill) {
      setMicroSkill(undefined);
      if (contextualMicro) setContextualMicro(false);
      else void request({ action: 'close' }).catch(error => setError(error.message));
    } else if (achievementsVisible) setAchievementsVisible(false);
    else if (discovery?.preview) closeDiscovery();
    else if (finish || progress || language || discovery || detective || promptLab) close();
    else if (active) { setWorld(null); setCue({ name: 'rest' }); }
    else if (embedded && !data.wardrobe) void request({ action: 'exit' }).catch(error => setError(error.message));
  }, [achievementsVisible, active, busy, close, closeDiscovery, contextualMicro, data.wardrobe, detective, discovery, finish, progress, language, microSkill, promptLab]);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !event.defaultPrevented && !engagement.open) back();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [back, engagement.open]);
  const observe = React.useCallback(async <T extends object>(
    pending: Promise<T>, completion: (response: T) => boolean,
  ) => {
    const opened = openedLesson.current;
    const state = await pending;
    if (opened === openedLesson.current) {
      const completed = completion(state);
      if (completed) {
        endEngagement();
        setUnitFinished(true);
      }
      if (opened && !showRoadmap) setReadyToContinue(opened.state !== 'completed' && completed);
    }
    return state;
  }, [endEngagement, showRoadmap]);
  async function watch<T extends object>(command: BridgeCommand) {
    const opened = openedLesson.current;
    const state = await observe(request<T>(command), activityCompleted);
    if (opened === openedLesson.current && 'command' in command && command.command === 'hint') engagement.hintRequested();
    return state;
  }
  const answer = React.useCallback((item: string, choice: Answer, resolution?: number) =>
    observe(request<Feedback>({ action: 'answer', item, choice, resolution }), state => state.progress.completed), [observe]);
  const hintRequested = engagement.hintRequested;
  const hint = React.useCallback(async (item: string) => {
    const opened = openedLesson.current;
    const response = await request<Hint>({ action: 'hint', item });
    if (opened === openedLesson.current) hintRequested();
    return response;
  }, [hintRequested]);
  async function begin(node: Node, index = world) {
    if (busy || !embedded || !node.playable || index === null) return;
    endEngagement();
    setBusy(true);
    setError('');
    try {
      switch (node.presentation) {
        case 'detective-v2': {
          const saved = await request<DetectiveState>({ action: 'detective-v2', stage: node.stage!, command: node.stage === 'secret' ? 'resume' : 'start' });
          setDetective(saved);
          break;
        }
        case 'prompt-lab-v2': {
          const saved = await request<PromptLabState>({ action: 'prompt-lab-v2', stage: node.stage!, command: 'start' });
          setPromptLab(saved);
          break;
        }
        case 'discovery-v1': {
          const saved = await request<DiscoveryState>({ action: 'discovery-student', stage: node.id, command: 'start' });
          setDiscovery({ stage: node.id, state: saved, preview: false });
          break;
        }
        case 'language-v1': {
          if (node.id === 'll-transfer' && !journey) {
            setJourney(await request<JourneyState>({ action: 'language-student', stage: 'journey', command: 'resume' }));
          }
          setLanguage(await request<LanguageState | LibraryState | ContextState | ReplyState | FinalState>({
            action: 'language-student', stage: node.id, command: 'start',
          }));
          break;
        }
        default:
          setProgress(await request<Progress>({ action: 'start', lesson: node.id }));
      }
      openedLesson.current = { ...node };
      setReadyToContinue(false);
      setUnitFinished(false);
      setFinish(undefined);
      setWorld(index);
      setCue({ name: 'challenge' });
    } catch (error) { setError((error as Error).message); }
    finally { setBusy(false); }
  }
  async function checkpoint(id: string) {
    if (busy) return;
    setBusy(true);
    setError('');
    try { setProgress(await watch<Progress>({ action: 'checkpoint', scene: id })); }
    catch (error) { setError((error as Error).message); }
    finally { setBusy(false); }
  }
  async function continueJourney() {
    const node = openedLesson.current;
    if (!readyToContinue || !node || !active || busy) return;
    setBusy(true);
    setError('');
    try {
      const snapshot = await refreshJourney();
      const updated = snapshot.worlds.find(entry => entry.id === active.id);
      const index = updated?.lessons.findIndex(lesson => lesson.id === node.id) ?? -1;
      if (!updated || index < 0 || updated.lessons[index].state !== 'completed') {
        throw new Error('ما تأكدنا من إكمال الدرس. حاول مرة ثانية.');
      }
      await request({ action: 'close' });
      clearLesson();
      const worldProgress = snapshot.achievements?.worlds.find(entry => entry.id === active.id);
      const newlyEarned = snapshot.achievements?.collectibles.filter(item =>
        item.earned && (item.world === active.id || item.world === null) &&
        !rewardOverview?.collectibles.some(previous => previous.earned && previous.id === item.id),
      );
      setFinish({
        lessonId: node.id, title: node.title, number: index + 1,
        worldComplete: worldProgress ? worldProgress.completed === worldProgress.total : worldCompleted(updated),
        worldTitle: updated.title, collectibles: newlyEarned,
        reward: data.wardrobe ? updated.lessons[index].reward : undefined,
        next: followingLesson(updated, index)?.id,
      });
      setCue({ name: 'celebrate' });
    } catch (issue) { setError((issue as Error).message); }
    finally { setBusy(false); }
  }
  function wearReward(reward: ChapterReward) {
    void request({ action: 'wardrobe', reward: reward.id }).catch(issue => setError(issue.message));
  }
  async function openAchievements() {
    if (busy || !rewardOverview) return;
    setBusy(true);
    setError('');
    try {
      if (world === null) journeyScroll.current = window.scrollY;
      await refreshJourney();
      clearLesson();
      setWorld(null);
      setCue({ name: 'rest' });
      setAchievementsVisible(true);
    } catch (error) { setError((error as Error).message); }
    finally { setBusy(false); }
  }
  const state = (node: Node) => stateLabels[node.state] ?? node.state;
  async function selectJourneyQuestion(id: string) {
    const saved = await request<JourneyState>({ action: 'language-student', stage: 'journey', command: 'select-starter', value: id });
    setJourney(saved);
    return saved;
  }
  async function goToDetective() {
    if (!developerRoadmap) {
      if (readyToContinue) await continueJourney();
      else close();
      return;
    }
    setBusy(true); setError('');
    try {
      const next = await request<World[]>({ action: 'worlds' });
      setWorlds(next);
      const index = next.findIndex(entry => entry.id === 'ai_detective');
      if (index < 0) throw new Error('عالم المحقق الذكي غير متاح الآن.');
      setLanguage(undefined); setProgress(undefined); setWorld(index); setCue({ name: 'world' });
    } catch (issue) { setError((issue as Error).message || 'ما قدرنا نفتح عالم المحقق الذكي.'); }
    finally { setBusy(false); }
  }
  async function openDiscovery(stage: string, preview = true) {
    setBusy(true);
    setError('');
    try {
      const saved = await request<DiscoveryState>({ action: preview ? 'discovery' : 'discovery-student', stage, command: 'start' });
      setDiscovery({ stage, state: saved, preview });
      activityCue('challenge');
    } catch (ex) { setError((ex as Error).message); }
    finally { setBusy(false); }
  }
  const journeyEntryVisible = active?.id === 'language_lab' && !!journey &&
    (journey.showPicker || !!journey.selected);
  return <LessonPaused.Provider value={engagement.open}><main data-world={world ?? 0}
    data-view={microSkill ? 'micro' : achievementsVisible ? 'achievements' : playing ? 'lesson' : 'map'} className={data.reduced ? 'reduce' : ''}>
    {!progress && <div className="atmosphere" aria-hidden="true"><i /><i /><i /></div>}
    <header className="bar">
      <span className="bar-wordmark"><img src={wordmark} alt="لَبِنة LABINA" /></span>
      <div className="bar-actions">
        {engagement.canRequest && <button className="back engagement-help" type="button" disabled={busy}
          onClick={engagement.show}>أبي مساعدة</button>}
        {!active && !playing && !achievementsVisible && !microSkill && data.wardrobe &&
          <button type="button" className="back" onClick={() => void request({ action: 'wardrobe' }).catch(error => setError(error.message))}>خزانتي</button>}
        {!active && !playing && !achievementsVisible && !microSkill && rewardOverview &&
          <button type="button" className="back" disabled={busy} onClick={() => void openAchievements()}>إنجازاتي</button>}
        {!active && !playing && !achievementsVisible && !microSkill && data.microAvailable && availableMicroWorlds.length > 0 &&
          <button type="button" className="back" disabled={busy} onClick={() => {
            setError('');
            setMicroSkill(microSkills[availableMicroWorlds[0].id][0][0]);
          }}>تحديات إضافية</button>}
        {engagement.canOptIn && <button className="back engagement-camera-toggle" type="button"
          onClick={engagement.toggleCamera}>
          {engagement.cameraOptIn ? 'إيقاف الكاميرا' : 'السماح بالكاميرا'}
        </button>}
        {engagement.canStartResumedCamera &&
          <button className="back engagement-camera-toggle" type="button" disabled={busy} onClick={engagement.startResumedCamera}>
            شغّل الكاميرا لهالدرس
          </button>}
        {(microSkill || achievementsVisible || active || playing || (embedded && !data.wardrobe)) &&
          <button type="button" className="back" disabled={busy} onClick={back}>
            {contextualMicro ? 'رجوع لختام الدرس' : microSkill || achievementsVisible ? 'رجوع للخريطة' : active || playing ? 'رجوع للعالم' : 'رجوع'}
          </button>}
        {engagement.canOptIn && <small className="engagement-camera-status" role="status">
          {engagement.cameraStatus || 'الكاميرا اختيارية للبحث. المعالجة على جهازك بدون رفع أو حفظ.'}
        </small>}
      </div>
    </header>
    <div ref={engagement.content} onClickCapture={engagement.startIntent}
      className={playing && !finish ? 'experience lesson-experience' : 'experience'}>
      {!playing && !achievementsVisible && !microSkill && <div className="intro">
        <h1 ref={heading} tabIndex={-1}>{active?.title ?? 'رحلة لَبِنة'}</h1>
        {!active && <p>اختر عالمًا لاستكشاف تحدياته</p>}
      </div>}
      {error && <p className="notice" role="alert">{error}</p>}
      {microSkill && <div className="micro-journey">
        {!contextualMicro && <h1 className="lesson-title">تحديات إضافية</h1>}
        {!contextualMicro && <label className="micro-skill-picker">اختر فكرة
          <select value={microSkill} onChange={event => setMicroSkill(event.currentTarget.value)}>
            {availableMicroWorlds.map(entry => <optgroup key={entry.id} label={entry.title}>
              {microSkills[entry.id].map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </optgroup>)}
          </select>
        </label>}
        <MicroActivity key={microSkill} skill={microSkill} send={request} cue={activityCue}
          context={contextualMicro && adaptive ? { lesson: adaptive.lesson, message: adaptive.recommendation.message_ar } : undefined}
          avatar={<Companion data={data} cue={cue} />} />
      </div>}
      {achievementsVisible && rewardOverview && <AchievementsPage summary={rewardOverview} avatar={<Companion data={data} cue={cue} />} />}
      {!progress && !active && !achievementsVisible && !microSkill && <ol className="trail" aria-label="عوالم لَبِنة">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M79 88 C76 75 24 86 26 70 S78 63 73 51 S14 50 25 35 S68 32 62 14" vectorEffect="non-scaling-stroke" /></svg>
        {worlds.map((entry, i) => {
          const tally = rewardOverview?.worlds.find(item => item.id === entry.id);
          const complete = tally?.completed ?? entry.lessons.filter(n => n.state === 'completed').length;
          const current = entry.lessons.find(n => n.state === 'current') ?? entry.lessons.find(n => n.state === 'available');
          const completeWorld = tally ? tally.completed === tally.total : worldCompleted(entry);
          const lock = entry.access && entry.access !== 'open' ? entry.access : undefined;
          const status = lock ? worldLockLabels[lock] : current ? stateLabels[current.state] :
            completeWorld ? '✓ مكتمل' : entry.lessons.some(n => n.state === 'unfinished') ? 'قيد الإعداد' : 'مغلق';
          const resume = resumeLesson(entry);
          return <li key={entry.id} data-island={i} data-state={lock ? 'locked' : current?.state ?? (completeWorld ? 'completed' : 'unfinished')}><button className="world-button" type="button"
            disabled={busy || !!lock || (!roadmapMode(entry) && !resume)} ref={entry.id === currentWorldId ? currentWorld : undefined} onClick={() => {
            journeyScroll.current = window.scrollY;
            setError('');
            if (roadmapMode(entry)) { setWorld(i); setCue({ name: 'world' }); }
            else if (resume) void begin(resume, i);
          }}>
            <span className="diorama"><img src={art[entry.id]} alt="" draggable={false} />
              <span className="world-effect" aria-hidden="true">
                {i === 2 ? <><b>أ</b><b>ب</b><b>ت</b></> : <><i /><i /><i /></>}
              </span>
            </span>
            <span className="world-label"><strong>{entry.title}</strong><small>{status} · {complete}/{tally?.total ?? entry.lessons.length}</small></span>
          </button></li>;
        })}
      </ol>}
      {discovery && <DiscoveryPreview key={discovery.stage} stage={discovery.stage} initial={discovery.state}
        avatar={<Companion data={data} cue={cue} />}
        send={(command, value, interests) => watch({ action: discovery.preview ? 'discovery' : 'discovery-student', stage: discovery.stage, command, value, interests })}
        cue={activityCue} />}
      {detective && <DetectiveV2 key={detective.experience === 'detective-v2' ? `${detective.stage}-${detective.lessonId}` : 'detective-secret'} initial={detective} avatar={<Companion data={data} cue={cue} />}
        send={(stage, command, value) => watch<DetectiveState>({ action: 'detective-v2', stage, command, value })} cue={activityCue} />}
      {promptLab && <PromptLabV2 key={`${promptLab.stage}-${promptLab.lessonId}`} initial={promptLab} avatar={<Companion data={data} cue={cue} />}
        send={(stage: string, command: PromptLabCommand, payload: PromptLabData = {}) => watch<PromptLabState>({ action: 'prompt-lab-v2', stage, command, ...payload })}
        cue={activityCue} />}
      {showRoadmap && !playing && active && <section className="map" aria-label="مسار التحديات">
        {world === 0 && webgl && visible && <button type="button" className="beacon" aria-label="حرّك مجسّم الاكتشاف"
          onClick={() => { setTurns(value => value + 1); setCue({ name: 'world' }); }}>
          <Canvas aria-hidden="true" dpr={[1, 1.4]} frameloop="demand" camera={{ position: [0, 0, 3.5] }}>
            <ambientLight intensity={1.5} /><directionalLight position={[3, 5, 4]} intensity={2.1} /><Beacon key={data.reduced ? turns : 'spring'} active={!data.reduced} turns={turns} />
          </Canvas></button>}
        {journeyEntryVisible && journey && <LanguageJourneyEntry state={journey} avatar={<Companion data={data} cue={cue} />}
          busy={busy} select={selectJourneyQuestion} />}
        <ol className="steps">
          {active.lessons.map((node, index) => {
            const playable = node.playable && embedded;
            return <li key={node.id} data-state={node.state}>
              <button type="button" disabled={!playable || busy} onClick={() => void begin(node)}>
                <span className="station-art" aria-hidden="true"><StationProp id={node.id} /><span className="node">{node.state === 'completed' ? '✓' : index + 1}</span></span>
                <span><strong>{node.title}</strong>{node.summary && <span className="station-summary">{node.summary}</span>}<small>{state(node)}</small></span>
              </button>
            </li>;
          })}
        </ol>
        {embedded && data.discoveryPreview && !data.fullJourneyPreview && active.id === 'discover_ai' && <section className="discovery-launch">
          <h2>معاينة المطوّر المحلية</h2>
          {discoveryStages.map(stage => <button key={stage} className="secondary" disabled={busy}
            onClick={() => void openDiscovery(stage)}>{active.lessons.find(lesson => lesson.id === stage)?.title ?? stage}</button>)}
        </section>}
        {busy && <p role="status">جارٍ فتح الدرس…</p>}
      </section>}
      {language && 'scenes' in language && <LanguageLesson initial={language} avatar={<Companion data={data} cue={cue} />}
        send={(command, value) => watch({ action: 'language-student', stage: 'll-01', command, value })} />}
      {language && 'steps' in language && !('kind' in language) && !('experience' in language) && <LanguageLibrary initial={language} avatar={<Companion data={data} cue={cue} />}
        send={(command, value) => watch({ action: 'language-student', stage: 'patterns', command, value })} />}
      {language && 'kind' in language && <LanguageContext initial={language} avatar={<Companion data={data} cue={cue} />}
        send={(command, value) => watch({ action: 'language-student', stage: 'context', command, value })} />}
      {language && 'experience' in language && language.experience === 'll04-reply' && <LanguageReply initial={language} avatar={<Companion data={data} cue={cue} />}
        send={(command, value) => watch<ReplyState>({ action: 'language-student', stage: 'prediction', command, value })}
        cue={activityCue} />}
      {language && 'experience' in language && language.experience === 'll05-final' && journey && <LanguageFinal initial={language} journey={journey}
        avatar={<Companion data={data} cue={cue} />}
        send={(command, value) => watch<FinalState>({ action: 'language-student', stage: 'll-transfer', command, value })}
        selectStarter={selectJourneyQuestion} toDetective={() => void goToDetective()} cue={activityCue} />}
      {progress?.vision && <VisionLesson initial={progress} avatar={<Companion data={data} cue={cue} />}
        submit={answer}
        hint={hint} checkpoint={id => watch<Progress>({ action: 'checkpoint', scene: id })}
        onFinish={() => { if (readyToContinue) void continueJourney(); else back(); }} />}
      {progress?.lesson.lab && <VisionStation key={progress.lesson.activity} initial={progress}
        avatar={<Companion data={data} cue={cue} />} send={request} submit={answer}
        checkpoint={(id, proof) => watch<Progress>({ action: 'checkpoint', scene: id, ...proof })}
        previewNext={nextVisionPreview && !busy ? () => void begin(nextVisionPreview) : undefined}
        finish={() => { if (readyToContinue) void continueJourney(); else back(); }} />}
      {genericLesson && <LessonProgress current={sceneIndex + 1} total={genericLesson.lesson.scenes.length} />}
      {genericLesson && scene && !practicing && <section className="question story">
        <CompanionMessage scene={scene.id} message={[scene.dialogue, scene.prompt].filter(Boolean).join(' ')} avatar={<Companion data={data} cue={cue} />} />
        <h1 ref={heading} className="lesson-title" tabIndex={-1}>{genericLesson.lesson.title}</h1>
        <p>{genericLesson.lesson.objective}</p>
        {nextScene && (sceneIndex === 0
          ? <LessonIntro started={false} disabled={busy} start={() => void checkpoint(nextScene.id)} />
          : <LessonContinue disabled={busy} onClick={() => void checkpoint(nextScene.id)} />)}
      </section>}
      {genericLesson && practicing && <>
        <CompanionMessage scene={scene?.id ?? genericLesson.lesson.activity}
          message={[scene?.dialogue, scene?.prompt].filter(Boolean).join(' ') || genericLesson.lesson.objective}
          avatar={<Companion data={data} cue={cue} />} />
        <ActivityHost key={genericLesson.lesson.activity} initial={genericLesson}
          submit={answer} reveal={hint} close={close} cue={activityCue} />
      </>}
      {genericLesson && practicing && nextScene && <button className="secondary" onClick={() => void checkpoint(nextScene.id)}>التالي</button>}
      {readyToContinue && (genericLesson || !progress && !(language && 'experience' in language && language.experience === 'll05-final')) && <div className="journey-continue">
        <button className="primary" disabled={busy} onClick={() => void continueJourney()}>كمّل!</button>
      </div>}
      {finish && !microSkill && <JourneyFinish result={finish} busy={busy} avatar={<Companion data={data} cue={cue} />}
        onNext={() => { const next = active?.lessons.find(node => node.id === finish.next); if (next) void begin(next); }}
        onWear={wearReward} onMap={back} onAchievements={() => void openAchievements()} />}
      {finish && !microSkill && adaptive?.lesson === finish.lessonId && <section className="journey-adaptive" aria-label="اقتراح لَبِنة">
        <CompanionMessage scene={adaptive.lesson} message={adaptive.recommendation.message_ar} avatar={<Companion data={data} cue={cue} />} />
        <button type="button" className="secondary" disabled={busy} onClick={() => {
          setContextualMicro(true);
          setMicroSkill(adaptive.recommendation.skill_id);
          setCue({ name: 'challenge' });
          window.scrollTo(0, 0);
        }}>جرّب مهمّة قصيرة</button>
      </section>}
    </div>
    {!playing && !achievementsVisible && !journeyEntryVisible && !microSkill && <Companion data={data} cue={cue} />}
    {embedded && data.tutorPreview && (!playing || finish || unitFinished || unitComplete) &&
      !achievementsVisible && !microSkill && !engagement.open && <AskLabna key={active?.id ?? 'hub'} disabled={busy}
      researchRequired={data.tutorResearchRequired}
      ask={(question, turn_id) => request<TutorReply>({ action: 'tutor-question', question, world: active?.id, turn_id })} />}
    {engagement.open && <EngagementSupportOverlay name={data.studentName} close={engagement.dismiss}
      companion={name => <Companion data={data} cue={{ name }} />} />}
  </main></LessonPaused.Provider>;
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
