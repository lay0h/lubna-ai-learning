import { createHash } from 'node:crypto';
import { cp, mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

const [distribution, model, target = 't14-preview'] = process.argv.slice(2);
if (!distribution || !model) throw new Error('Pass the local Tasks Vision package directory and Face Landmarker model path.');
const hosted = target === 'hosted-t14-research';
if (!hosted && !['t14-preview', 'team-testing'].includes(target)) throw new Error('Choose an isolated research build.');
const pkg = JSON.parse(await readFile(join(distribution, 'package.json'), 'utf8'));
if (pkg.name !== '@mediapipe/tasks-vision' || pkg.version !== '0.10.21') throw new Error('Use Tasks Vision 0.10.21.');
const binary = await readFile(model);
const hash = createHash('sha256').update(binary).digest('hex');
if (hash !== '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff') {
  throw new Error('The Face Landmarker model checksum does not match the reviewed artifact.');
}
const build = new URL(`../../apps/student/build/${hosted ? 'hosted-classroom' : target}/`, import.meta.url);
await readFile(new URL('index.html', build));
const destination = new URL(hosted ? '../hosted-t14-research/' : 't14-runtime/', build);
await mkdir(destination, { recursive: true });
for (const file of ['vision_bundle.mjs', 'wasm']) {
  await cp(join(distribution, file), new URL(file, destination), { recursive: true });
}
for (const file of ['camera-host.mjs', 'engagement-policy.mjs', 'support-suggestion.mjs']) {
  await cp(new URL(file, import.meta.url), new URL(file, destination));
}
await writeFile(new URL('face_landmarker.task', destination), binary);
