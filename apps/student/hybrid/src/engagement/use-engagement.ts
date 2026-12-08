import { useCallback, useLayoutEffect, useRef, useState, type MouseEvent } from 'react';
import { SupportSession } from './session.mjs';

export type CameraCommand = 'enable' | 'pause' | 'resume' | 'stop';
export type CameraEvent = 'active' | 'permission-denied' | 'unavailable' | 'revoked' | 'trigger';

type Options = {
  active: boolean;
  visible: boolean;
  busy: boolean;
  researchCamera: boolean;
  camera: (command: CameraCommand) => void;
  cameraEvents: EventTarget;
};

export function useEngagement({ active, visible, busy, researchCamera, camera, cameraEvents }: Options) {
  const session = useRef(new SupportSession());
  const content = useRef<HTMLDivElement>(null);
  const [starting, setStarting] = useState(false);
  const [intro, setIntro] = useState(true);
  const [overlay, setOverlay] = useState(false);
  const [cameraOptIn, setCameraOptIn] = useState(false);
  const [cameraStatus, setCameraStatus] = useState('');
  const cameraEngaged = useRef(false);
  const usable = active && !intro;
  const available = usable && visible && !overlay;
  const shouldCapture = researchCamera && cameraOptIn && available && session.current.started;
  const canStartResumedCamera = researchCamera && cameraOptIn && available && !session.current.started && !starting;
  const canNotify = useRef(false);
  useLayoutEffect(() => {
    canNotify.current = available;
  }, [available]);

  useLayoutEffect(() => {
    const root = content.current;
    if (!active || !root) return;
    const check = () => setIntro(Boolean(root.querySelector('[data-unit-start]')));
    check();
    const observer = new MutationObserver(check);
    observer.observe(root, { childList: true, subtree: true });
    return () => observer.disconnect();
  }, [active]);

  const end = useCallback(() => {
    session.current.end();
    setStarting(false);
    setIntro(true);
    setOverlay(false);
    cameraEngaged.current = false;
    setCameraStatus('');
    if (researchCamera) camera('stop');
  }, [camera, researchCamera]);

  useLayoutEffect(() => {
    if (!active) end();
  }, [active, end]);

  function startIntent(event: MouseEvent<HTMLDivElement>) {
    if (active && event.target instanceof Element && event.target.closest('[data-unit-start]')) {
      setStarting(true);
    }
  }

  useLayoutEffect(() => {
    if (active && starting && !intro) {
      session.current.start();
      setStarting(false);
    }
  }, [active, starting, intro]);

  useLayoutEffect(() => {
    if (!researchCamera) return;
    const handler = (message: Event) => {
      const event = (message as CustomEvent<CameraEvent>).detail;
      if (!cameraOptIn) return;
      if (event === 'trigger' && session.current.notify(shouldCapture && !busy)) setOverlay(true);
      if (event === 'active' && shouldCapture) setCameraStatus('الكاميرا شغّالة للبحث المحلي.');
      if (event === 'permission-denied' || event === 'unavailable' || event === 'revoked') {
        cameraEngaged.current = false;
        setCameraOptIn(false);
        if (event === 'permission-denied') {
          setCameraStatus('اسمح بالكاميرا من أذونات الموقع بجانب عنوان الصفحة، ثم جرّب مرة ثانية.');
        } else {
          setCameraStatus(event === 'revoked' ? 'توقفت الكاميرا.' : 'الكاميرا غير متاحة. تقدر تكمّل الدرس.');
        }
      }
    };
    cameraEvents.addEventListener('camera', handler);
    return () => cameraEvents.removeEventListener('camera', handler);
  }, [busy, cameraEvents, cameraOptIn, researchCamera, shouldCapture]);

  useLayoutEffect(() => {
    if (!shouldCapture) {
      if (cameraEngaged.current) camera('pause');
      return;
    }
    if (cameraEngaged.current) {
      camera('resume');
    } else {
      cameraEngaged.current = true;
      setCameraStatus('جارٍ طلب إذن الكاميرا…');
      camera('enable');
    }
  }, [camera, shouldCapture]);

  // A successful hint is a voluntary request. We use the request count only,
  // without reading answers, feedback, hints, or academic outcomes.
  const hintRequested = useCallback(() => {
    if (session.current.hintRequested(canNotify.current)) setOverlay(true);
  }, []);

  function toggleCamera() {
    if (!researchCamera) return;
    if (cameraOptIn) {
      cameraEngaged.current = false;
      camera('stop');
    }
    setCameraStatus('');
    setCameraOptIn(!cameraOptIn);
  }

  let status = cameraStatus;
  if (cameraOptIn && !shouldCapture) {
    if (session.current.started) status = 'الكاميرا متوقفة مؤقتًا.';
    else status = usable ? '' : 'تشتغل الكاميرا بعد ما تبدأ الدرس.';
  }

  return {
    content, end, startIntent, hintRequested, cameraOptIn, toggleCamera, cameraStatus: status,
    canStartResumedCamera,
    startResumedCamera: () => { if (canStartResumedCamera) setStarting(true); },
    canRequest: usable,
    canOptIn: researchCamera,
    open: active && overlay,
    show: () => { if (available && !busy) setOverlay(true); },
    dismiss: () => setOverlay(false),
  };
}
