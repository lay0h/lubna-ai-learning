import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cooldownMs, SupportSession } from '../../apps/student/hybrid/src/engagement/session.mjs';
import { emptyBoard, playRound, result } from '../../apps/student/hybrid/src/engagement/tic-tac-toe.mjs';
import { allowsResearchCameraOrigin, faceSignals, hasResearchOnset } from './camera-host.mjs';
import { AdultMotionEngine, FINAL_CONFIG } from './engagement-policy.mjs';

test('hosted camera requires HTTPS with the exact same-origin protected runtime', () => {
  const prefix = '/v1/schools/synthetic-render/learning/t14-research/';
  const page = new URL('https://demo.example.test/');
  const runtime = new URL(prefix + 'camera-host.mjs', page);
  assert.equal(allowsResearchCameraOrigin(page, runtime, true), true);
  assert.equal(allowsResearchCameraOrigin(page, runtime, false), false);
  assert.equal(allowsResearchCameraOrigin(page, 'https://another.example.test' + runtime.pathname, true), false);
  assert.equal(allowsResearchCameraOrigin(page, new URL('/t14-runtime/camera-host.mjs', page), true), false);
  const insecure = new URL('http://demo.example.test/');
  assert.equal(allowsResearchCameraOrigin(insecure, new URL(runtime.pathname, insecure), true), false);
  const local = new URL('http://127.0.0.1:8014/');
  assert.equal(allowsResearchCameraOrigin(local, new URL('/t14-runtime/camera-host.mjs', local), true), true);
});

test('first notification is immediate, cooldown crosses lessons, expiry requires a new event', () => {
  let now = 0;
  const support = new SupportSession(() => now);
  assert.equal(support.notify(true), false);
  support.start();
  now = 4 * 60_000;
  assert.equal(support.notify(true), true);
  now = 6 * 60_000;
  assert.equal(support.notify(true), false);
  support.end();
  support.start();
  now = 4 * 60_000 + cooldownMs - 1;
  assert.equal(support.notify(true), false);
  now++;
  assert.equal(support.notify(false), false);
  assert.equal(support.nextNotification, now);
  now += 120_000;
  assert.equal(support.notify(true), true);
});

test('hint requests have to be new, active and voluntary', () => {
  let now = 0;
  const support = new SupportSession(() => now);
  support.start();
  assert.equal(support.hintRequested(false), false);
  assert.equal(support.hintRequested(true), false);
  assert.equal(support.hintRequested(true), true);
  assert.equal(support.hintRequested(true), false);
  assert.equal(support.hintRequested(true), false);
  now = cooldownMs;
  assert.equal(support.hintRequested(true), false);
  assert.equal(support.hintRequested(true), true);
});

test('face features use proportions without classifying absence as a movement', () => {
  assert.deepEqual(faceSignals({ faceLandmarks: [] }, 320, 240), { present: false });
  const points = [];
  points[234] = { x: .1, y: .2 };
  points[454] = { x: .9, y: .2 };
  points[1] = { x: .7, y: .2 };
  const feature = (name, score) => ({ categoryName: name, score });
  const detection = { faceLandmarks: [points], faceBlendshapes: [{
    categories: [feature('jawOpen', .8), feature('eyeBlinkLeft', .2), feature('eyeBlinkRight', .2)],
  }] };
  const input = faceSignals(detection, 320, 240);
  assert.ok(Math.abs(input.turn - .5) < 1e-9);
  const engine = new AdultMotionEngine();
  let previous = {};
  for (let time = 0; time <= FINAL_CONFIG.absenceMs; time += 200) {
    const flags = engine.update(time, { present: false });
    assert.equal(hasResearchOnset(flags, previous), false);
    previous = flags;
  }
  assert.equal(previous.absent, true);
});

for (const [signal, duration, movement] of [
  ['mouth', FINAL_CONFIG.mouthMs, { jaw: .8 }],
  ['eyes', FINAL_CONFIG.eyeMs, { eyeL: .8, eyeR: .8 }],
  ['turn', FINAL_CONFIG.turnMs, { turn: .5 }],
]) {
  test(`sustained ${signal} is sufficient on its own and only triggers on onset`, () => {
    const engine = new AdultMotionEngine();
    let previous = {};
    for (let time = 0; time <= duration + 400; time += 200) {
      const flags = engine.update(time, { present: true, ...movement });
      assert.equal(hasResearchOnset(flags, previous), time === duration);
      previous = flags;
    }
    const afterGap = engine.update(duration + 1000, { present: true, ...movement });
    assert.equal(afterGap[signal], false);
    assert.equal(hasResearchOnset(afterGap, previous), false);
  });
}

test('a distinct movement can start while another movement stays active', () => {
  const engine = new AdultMotionEngine();
  const onsets = [];
  let previous = {};
  for (let time = 0; time <= 2400; time += 200) {
    const flags = engine.update(time, {
      present: true, jaw: .8, eyeL: time >= 1200 ? .8 : 0, eyeR: time >= 1200 ? .8 : 0,
    });
    if (hasResearchOnset(flags, previous)) onsets.push(time);
    previous = flags;
  }
  assert.deepEqual(onsets, [1400, 2000]);
});

test('local game handles wins, losses, draws, tactical moves and invalid moves', () => {
  const empty = emptyBoard();
  const first = playRound(empty, 0, false, () => 0);
  assert.deepEqual(first.slice(0, 3), ['X', 'O', null]);
  assert.equal(empty[0], null);
  assert.equal(playRound(first, 1, true), first);
  assert.equal(playRound(first, 1.5, true), first);
  const won = ['X', 'X', null, 'O', 'O', null, null, null, null];
  assert.equal(result(playRound(won, 2, true)), 'X');
  assert.equal(result(playRound(won, 6, true)), 'O');
  const draw = ['X','O','X','X','O','O','O','X',null];
  assert.equal(result(playRound(draw, 8, true)), 'draw');
  const blocked = playRound(['X','O',null,null,null,null,null,null,null], 8, true);
  assert.equal(blocked[4], 'O');
});
