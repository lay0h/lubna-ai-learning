import { createRocketCanvas } from './upstream/t06/sample-image.js';
import { createThroughEyesScreen } from './upstream/t06/screens/through-eyes.js';
import { createPixelDiscoveryScreen } from './upstream/t06/screens/pixel-discovery.js';
import { createColourLabScreen } from './upstream/t06/screens/colour-lab.js';
import { createResolutionScreen } from './upstream/t06/screens/resolution.js';
import { createSkillUnlockedScreen } from './upstream/t06/screens/skill-unlocked.js';

async function sourceCanvas(uri) {
  if (!uri) return createRocketCanvas();
  const image = new Image();
  image.src = uri;
  await image.decode();
  const canvas = document.createElement('canvas');
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  canvas.getContext('2d', { willReadFrequently: true }).drawImage(image, 0, 0);
  return canvas;
}

const factories = {
  'through-eyes': createThroughEyesScreen,
  'pixel-discovery': createPixelDiscoveryScreen,
  'colour-lab': createColourLabScreen,
  resolution: createResolutionScreen,
  'skill-unlocked': createSkillUnlockedScreen,
};

export async function mountVisionScene(root, vision, scene, progress, adapter, close, cancelled) {
  const canvas = await sourceCanvas(scene.id === 'resolution' ? vision.challengeImage : vision.explorationImage);
  if (cancelled()) return;
  const source = { canvas, image: canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height) };
  const item = id => progress.lesson.items.find(entry => entry.id === id);
  const rgb = ([r, g, b]) => ({ r, g, b });
  const remembered = Object.fromEntries(Object.entries(progress.itemState).map(([id, entry]) => [id, {
    ...entry, hintsUsed: entry.hints.length, correct: progress.correct.includes(id),
    lastAnswer: Array.isArray(entry.lastAnswer) ? rgb(entry.lastAnswer) : entry.lastAnswer,
  }]));
  const lesson = {
    ...vision,
    image: { alt: vision.explorationImage ? 'رسم توضيحي لتجربة البكسلات' : vision.image.alt },
    throughEyes: { ...vision.throughEyes, question: item('through-eyes-warmup') },
    colourLab: {
      note: progress.lesson.note,
      targets: progress.lesson.items.filter(entry => entry.target)
        .map(entry => ({ ...entry, name: entry.prompt, target: rgb(entry.target) })),
    },
    resolution: { ...vision.resolution, item: item('resolution-guess') },
    assessment: { ...vision.assessment, items: progress.lesson.items.filter(entry => entry.scene === 'skill-unlocked') },
  };
  const evidence = { practice: { ...remembered }, assessment: { ...remembered }, warmup: null };
  const built = factories[scene.id]({
    lesson, screen: { ...scene, dialogue: scene.id === 'colour-lab' ? scene.dialogue : [] },
    source, evidence, emit: () => {}, onResult: close,
    adapter: scene.id === 'colour-lab' ? {
      ...adapter, activeItem: progress.activeItem,
      answer: async (id, { r, g, b }) => ({ ...await adapter.answer(id, [r, g, b]), answer: { r, g, b } }),
    } : { ...adapter, resolution: remembered['resolution-guess']?.lastResolution },
  });
  root.replaceChildren(built.node);
  built.onShow?.();
  return () => built.cleanup?.();
}
