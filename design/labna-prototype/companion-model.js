import {
  Box3, HemisphereLight, DirectionalLight, OrthographicCamera, Scene, Vector3,
  WebGLRenderer,
} from "../../apps/student/hybrid/node_modules/three/build/three.module.js";
import { GLTFLoader } from "../../apps/student/hybrid/node_modules/three/examples/jsm/loaders/GLTFLoader.js";
import modelUrl from "../../apps/student/assets/companion.glb?url";

export async function drawCompanion(canvas) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new Scene();
  const { scene: mascot } = await new GLTFLoader().loadAsync(modelUrl);
  mascot.traverse((part) => {
    if (!part.isMesh) return;
    for (const material of [part.material].flat()) {
      material.normalScale?.multiplyScalar(.34);
      material.metalness *= .68;
    }
  });
  const bounds = new Box3().setFromObject(mascot);
  const center = bounds.getCenter(new Vector3());
  const size = bounds.getSize(new Vector3());
  const halfFrame = Math.max(size.x, size.y, size.z) * .54;
  const camera = new OrthographicCamera(
    -halfFrame, halfFrame, halfFrame, -halfFrame, .01, halfFrame * 8,
  );
  camera.position.copy(center).add(new Vector3(0, 0, halfFrame * 4));
  camera.lookAt(center);
  scene.add(mascot);
  scene.add(new HemisphereLight(0xfff7e6, 0x689a9c, 2.2));
  const daylight = new DirectionalLight(0xfff4df, 2.1);
  daylight.position.set(-3, 5, 4);
  scene.add(daylight);

  // The canvas is a static render. Welcome motion transforms the canvas layers.
  function render() {
    const side = canvas.clientWidth;
    if (!side) return;
    renderer.setSize(side, side, false);
    renderer.render(scene, camera);
  }

  render();
  new ResizeObserver(render).observe(canvas);
}
