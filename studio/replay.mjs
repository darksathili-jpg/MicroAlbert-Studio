export const neutral = Object.freeze({
  yaw: 0, pitch: 0, roll: 0, blinkLeft: 0, blinkRight: 0,
  gazeX: 0, gazeY: 0, smile: 0, jawOpen: 0, mouthRound: 0, mouthStretch: 0,
});

export const limits = Object.freeze({
  yaw: [-20, 20], pitch: [-15, 15], roll: [-15, 15],
  blinkLeft: [0, 1], blinkRight: [0, 1], gazeX: [-1, 1], gazeY: [-1, 1],
  smile: [0, 1], jawOpen: [0, 1], mouthRound: [0, 1], mouthStretch: [0, 1],
});

export function normalize(values = {}) {
  const frame = {};
  for (const [channel, [min, max]] of Object.entries(limits)) {
    const value = values[channel];
    frame[channel] = Number.isFinite(value) ? Math.max(min, Math.min(max, value)) : 0;
  }
  return frame;
}

function between(start, end, amount) {
  const weight = amount * amount * (3 - 2 * amount);
  return Object.fromEntries(Object.keys(neutral).map(channel => [
    channel, start[channel] + (end[channel] - start[channel]) * weight,
  ]));
}

const scriptedFrames = [
  [0, {}], [4, {}], [5, { smile: .35 }], [7, {}],
  [7.18, { blinkLeft: 1 }], [7.42, {}], [8.18, { blinkRight: 1 }], [8.42, {}],
  [10, {}], [24, { smile: .18 }], [25, {}], [26.5, { smile: .85, gazeX: -1 }],
  [29, { smile: .45, gazeX: 1 }], [31.5, { gazeY: -1 }], [34, { gazeY: 1 }],
  [35, {}], [36, { jawOpen: 1 }], [37, { jawOpen: .58, mouthRound: 1 }],
  [38, { jawOpen: .32, mouthStretch: 1 }], [39, {}], [40, {}], [41.5, { yaw: 20 }],
  [43, { yaw: -20 }], [44.5, { pitch: 15 }], [46, { pitch: -15 }],
  [47.5, { roll: 15 }], [49, { roll: -15 }], [50, { yaw: 13, gazeX: .5, smile: .4 }],
  [50.18, { yaw: 13, gazeX: .5, smile: .4 }], [50.9, {}], [54, {}],
  [55, { yaw: -12, smile: .65 }], [58, { smile: .2 }], [60, {}],
].map(([seconds, values]) => [seconds * 1000, normalize(values)]);

export function replayAt(ms, mouthCues = []) {
  const time = Number.isFinite(ms) ? Math.max(0, Math.min(60000, ms)) : 0;
  const right = Math.max(1, scriptedFrames.findIndex(([timestamp]) => timestamp >= time));
  const [start, from] = scriptedFrames[right - 1];
  const [end, to] = scriptedFrames[right];
  const result = between(from, to, (time - start) / (end - start));
  const next = mouthCues.findIndex(cue => cue.ms >= time);
  if (next > 0) {
    const a = mouthCues[next - 1];
    const b = mouthCues[next];
    const weight = b.ms > a.ms ? (time - a.ms) / (b.ms - a.ms) : 1;
    const mix = channel => (a[channel] ?? 0) * (1 - weight) + (b[channel] ?? 0) * weight;
    Object.assign(result, { jawOpen: mix('jawOpen'), mouthRound: mix('mouthRound'), mouthStretch: mix('mouthStretch') });
  }
  return {
    ...normalize(result), timestamp: time, tracked: time < 50000 || time >= 54000,
    segment: time < 10000 ? 'Neutralité et calibration' : time < 25000 ? 'Parole' :
      time < 40000 ? 'Expressions et regards' : time < 50000 ? 'Rotations' : 'Perte et reprise',
  };
}
