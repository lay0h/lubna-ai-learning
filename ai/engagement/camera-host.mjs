import { AdultCameraSession, AdultMotionEngine } from './engagement-policy.mjs';

export function faceSignals(result, width, height) {
  const points = result.faceLandmarks[0];
  if (!points) return { present: false };
  const shapes = result.faceBlendshapes[0]?.categories ?? [];
  const score = name => shapes.find(item => item.categoryName === name)?.score;
  const [left, right, nose] = [points[234], points[454], points[1]];
  const dx = (right.x - left.x) * width;
  const dy = (right.y - left.y) * height;
  const distance = dx * dx + dy * dy;
  const position = distance > 0
    ? ((nose.x - left.x) * width * dx + (nose.y - left.y) * height * dy) / distance : .5;
  return {
    present: true, jaw: score('jawOpen'), eyeL: score('eyeBlinkLeft'),
    eyeR: score('eyeBlinkRight'), turn: 2 * position - 1,
  };
}

export function hasResearchOnset(current, previous) {
  return (current.mouth && !previous.mouth) ||
    (current.eyes && !previous.eyes) ||
    (current.turn && !previous.turn);
}

export function allowsResearchCameraOrigin(page, moduleUrl, secureContext) {
  const module = new URL(moduleUrl);
  if (module.origin !== page.origin) return false;
  if (['127.0.0.1', '[::1]', 'localhost'].includes(page.hostname)) return true;
  return secureContext && page.protocol === 'https:'
    && module.pathname === '/v1/schools/synthetic-render/learning/t14-research/camera-host.mjs';
}

async function loadModel() {
  const { FaceLandmarker, FilesetResolver } = await import('./vision_bundle.mjs');
  const wasm = new URL('./wasm/', import.meta.url).href.replace(/\/$/, '');
  return FaceLandmarker.createFromOptions(await FilesetResolver.forVisionTasks(wasm), {
    baseOptions: { modelAssetPath: new URL('./face_landmarker.task', import.meta.url).href },
    runningMode: 'VIDEO', numFaces: 1, outputFaceBlendshapes: true,
  });
}

export function createResearchCamera(notify, openModel = loadModel) {
  const media = navigator.mediaDevices;
  const engine = new AdultMotionEngine();
  const video = document.createElement('video');
  video.muted = true;
  video.playsInline = true;
  const allowedOrigin = allowsResearchCameraOrigin(location, import.meta.url, window.isSecureContext);
  let consent = false, requestedForeground = false, foreground = false, generation = 0, animation = 0;
  let model, lastSample = -Infinity, lastVideoTime = -1, previousFlags = {};
  let permission, previousPermission;
  let permissionDenied = false;
  const camera = new AdultCameraSession(async constraints => {
    const current = generation;
    try {
      return await media.getUserMedia(constraints);
    } catch (issue) {
      if (current === generation) permissionDenied = issue?.name === 'NotAllowedError';
      throw issue;
    }
  });

  function pauseCapture() {
    foreground = false;
    generation++;
    camera.setForeground(false);
    cancelAnimationFrame(animation);
    video.pause();
    video.srcObject = null;
    engine.reset();
    lastSample = -Infinity;
    lastVideoTime = -1;
    previousFlags = {};
  }

  function pause() {
    requestedForeground = false;
    pauseCapture();
  }

  function stop() {
    pause();
    consent = false;
    camera.setAdultResearchConsent(false);
    const detector = model;
    model = undefined;
    void detector?.then(value => value.close(), () => {});
  }

  function revoke() {
    if (!consent) return;
    stop();
    notify('revoked');
  }

  function unavailable(event = 'unavailable') {
    stop();
    notify(event);
  }

  async function capture() {
    if (!consent || !requestedForeground || foreground || document.hidden) return;
    foreground = true;
    const current = ++generation;
    permissionDenied = false;
    camera.setForeground(true);
    try {
      const enabled = await camera.enable();
      if (current !== generation) return;
      if (!enabled) {
        unavailable(permissionDenied ? 'permission-denied' : 'unavailable');
        return;
      }
      const stream = camera.stream;
      stream.getVideoTracks()[0].addEventListener('ended', () => {
        if (current === generation) revoke();
      }, { once: true });
      video.srcObject = stream;
      await video.play();
      if (current !== generation) return;
      model ??= openModel();
      const detector = await model;
      if (current !== generation) return;
      notify('active');

      function tick(now) {
        if (current !== generation) return;
        if (now - lastSample >= 180 && video.readyState >= 2 && video.currentTime !== lastVideoTime) {
          lastVideoTime = video.currentTime;
          lastSample = now;
          try {
            const signals = faceSignals(detector.detectForVideo(video, now), video.videoWidth, video.videoHeight);
            const flags = engine.update(now, signals);
            const newObservation = hasResearchOnset(flags, previousFlags);
            previousFlags = flags;
            if (newObservation) notify('trigger');
          } catch {
            unavailable();
            return;
          }
        }
        animation = requestAnimationFrame(tick);
      }
      animation = requestAnimationFrame(tick);
    } catch {
      if (current === generation) unavailable();
    }
  }

  function resume() {
    requestedForeground = true;
    return capture();
  }

  const onPermissionChange = () => {
    const state = permission?.state;
    if (previousPermission === 'granted' && state !== 'granted') revoke();
    previousPermission = state;
  };
  async function enable() {
    if (consent) return;
    if (!allowedOrigin || !media) { unavailable(); return; }
    consent = true;
    camera.setAdultResearchConsent(true);
    navigator.permissions?.query({ name: 'camera' }).then(status => {
      if (!consent || permission === status) return;
      permission?.removeEventListener('change', onPermissionChange);
      permission = status;
      previousPermission = undefined;
      permission.addEventListener('change', onPermissionChange);
      onPermissionChange();
    }).catch(() => { /* Track end also reports revoked capture. */ });
    await resume();
  }

  const visibility = () => { if (document.hidden) pauseCapture(); else void capture(); };
  document.addEventListener('visibilitychange', visibility);
  window.addEventListener('pagehide', stop);
  return {
    enable, pause, resume, stop,
    dispose() {
      stop();
      permission?.removeEventListener('change', onPermissionChange);
      document.removeEventListener('visibilitychange', visibility);
      window.removeEventListener('pagehide', stop);
    },
  };
}

globalThis.labnaCreateResearchCamera = createResearchCamera;
