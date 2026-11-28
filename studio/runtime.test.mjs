import assert from 'node:assert/strict';
import test from 'node:test';
import { neutral, normalize, replayAt } from './replay.mjs';
import { mediapipeExpression, TrackingFilter } from './tracking.mjs';
import { layerPose } from './renderer.mjs';

test('le replay déterministe atteint les regards et rotations contractuels et signale la perte', () => {
  const snapshots = [7180, 8180, 28000, 41500, 43000, 44500, 46000, 47500, 49000, 51000, 55000];
  assert.deepEqual(snapshots.map(ms => replayAt(ms)), snapshots.map(ms => replayAt(ms)));
  assert.equal(replayAt(41500).yaw, 20);
  assert.equal(replayAt(43000).yaw, -20);
  assert.equal(replayAt(44500).pitch, 15);
  assert.equal(replayAt(46000).pitch, -15);
  assert.equal(replayAt(47500).roll, 15);
  assert.equal(replayAt(49000).roll, -15);
  assert.equal(replayAt(51000).tracked, false);
  assert.equal(replayAt(55000).tracked, true);
});

test('les yeux anatomiques restent séparés de l’adaptateur jusqu’aux calques animés', () => {
  const input = mediapipeExpression({
    faceBlendshapes: [{ categories: [
      { categoryName: 'eyeBlinkLeft', score: 1 },
      { categoryName: 'eyeBlinkRight', score: 0 },
    ] }],
    facialTransformationMatrixes: [{ data: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] }],
  });
  const body = { width: 2048, height: 2048 };
  assert.equal(layerPose({ id: 'lid-left', pivot: [.6, .4] }, body, input).opacity, 1);
  assert.equal(layerPose({ id: 'lid-right', pivot: [.4, .4] }, body, input).opacity, 0);
  assert.equal(replayAt(7180).blinkLeft, 1);
  assert.equal(replayAt(8180).blinkRight, 1);
});

test('le filtre rejette NaN et les horodatages rétrogrades, tient puis revient au neutre', () => {
  const filter = new TrackingFilter();
  assert.equal(filter.update({ ...neutral, yaw: 17 }, 100), true);
  assert.equal(filter.update({ ...neutral, yaw: NaN }, 110), false);
  assert.equal(filter.update({ ...neutral, yaw: -17 }, 90), false);
  assert.equal(filter.sample(110).yaw, filter.sample(100).yaw);
  assert.equal(filter.sample(282).tracked, false);
  assert.ok(filter.sample(500).yaw > 0);
  assert.equal(filter.sample(1000).yaw, 0);
  assert.equal(filter.update({ ...neutral, yaw: -17 }, 1001), true);
  assert.equal(filter.sample(1001).tracked, true);
  assert.ok(filter.sample(1001).yaw < 0);
  assert.equal(normalize({ yaw: Infinity }).yaw, 0);
});

test('la calibration soustrait la pose et l’expression médianes', () => {
  const filter = new TrackingFilter();
  filter.startCalibration();
  for (let index = 0; index < 24; index++) filter.update({ ...neutral, yaw: 7, jawOpen: .18 }, index * 33);
  assert.equal(filter.calibrating, false);
  for (let index = 24; index < 48; index++) filter.update({ ...neutral, yaw: 7, jawOpen: .18 }, index * 33);
  assert.ok(Math.abs(filter.sample(1600).yaw) < .0001);
  assert.ok(Math.abs(filter.sample(1600).jawOpen) < .0001);
});

test('le replay interpole les paramètres de parole aux timestamps fournis', () => {
  const cues = [{ ms: 11000, jawOpen: 0 }, { ms: 11200, jawOpen: 1, mouthRound: .5 }];
  assert.equal(replayAt(11100, cues).jawOpen, .5);
  assert.equal(replayAt(11100, cues).mouthRound, .25);
  assert.equal(replayAt(11250, cues).jawOpen, 0);
  assert.equal(replayAt(10000, cues).jawOpen, 0);
});

test('la pose MediaPipe décode une rotation colonne-major indépendamment de la translation', () => {
  const angle = Math.PI / 9;
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  const result = matrix => mediapipeExpression({
    faceBlendshapes: [{ categories: [{ categoryName: 'jawOpen', score: 0 }] }],
    facialTransformationMatrixes: [{ data: matrix }],
  });
  const yaw = result([c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 5, -4, -60, 1]);
  const pitch = result([1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 5, -4, -60, 1]);
  const roll = result([c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0, 5, -4, -60, 1]);
  assert.ok(Math.abs(yaw.yaw - 20) < 1e-9);
  assert.ok(Math.abs(pitch.pitch - 20) < 1e-9);
  assert.ok(Math.abs(roll.roll - 20) < 1e-9);
});
