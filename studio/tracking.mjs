import { limits, neutral, normalize } from './replay.mjs';

const pose = new Set(['yaw', 'pitch', 'roll']);
const holdMs = 180;
const fadeMs = 720;
const degrees = 180 / Math.PI;
const safeAverage = (a, b) => ((a ?? 0) + (b ?? 0)) / 2;

export function mediapipeExpression(result) {
  const factors = result.faceBlendshapes?.[0]?.categories;
  const matrix = result.facialTransformationMatrixes?.[0]?.data;
  if (!factors?.length || matrix?.length !== 16 ||
      !matrix.every(Number.isFinite) || !factors.every(item => Number.isFinite(item.score))) {
    return null;
  }
  const value = Object.fromEntries(factors.map(({ categoryName, score }) => [categoryName, score]));
  // The live WASM output stores the transformation column-major (translation at 12–14).
  // The input camera remains unmirrored. Screen gaze is positive right/down.
  const xLength = Math.hypot(matrix[0], matrix[1], matrix[2]);
  if (xLength < 0.00001) return null;
  return {
    yaw: Math.asin(Math.max(-1, Math.min(1, -matrix[2] / xLength))) * degrees,
    pitch: Math.atan2(matrix[6], matrix[10]) * degrees,
    roll: Math.atan2(-matrix[1], matrix[0]) * degrees,
    blinkLeft: value.eyeBlinkLeft, blinkRight: value.eyeBlinkRight,
    gazeX: safeAverage(value.eyeLookOutLeft, value.eyeLookInRight) -
      safeAverage(value.eyeLookInLeft, value.eyeLookOutRight),
    gazeY: safeAverage(value.eyeLookDownLeft, value.eyeLookDownRight) -
      safeAverage(value.eyeLookUpLeft, value.eyeLookUpRight),
    smile: safeAverage(value.mouthSmileLeft, value.mouthSmileRight),
    jawOpen: value.jawOpen,
    mouthRound: Math.max(value.mouthPucker ?? 0, value.mouthFunnel ?? 0),
    mouthStretch: safeAverage(value.mouthStretchLeft, value.mouthStretchRight),
  };
}

export class TrackingFilter {
  #filtered = { ...neutral };
  #baseline = { ...neutral };
  #lastTimestamp = -Infinity;
  #calibration = null;

  startCalibration() {
    this.#calibration = [];
  }

  reset() {
    this.#filtered = { ...neutral };
    this.#lastTimestamp = -Infinity;
    this.#calibration = null;
  }

  get calibrating() { return this.#calibration !== null; }

  update(raw, timestamp) {
    if (!raw || !Number.isFinite(timestamp) || timestamp <= this.#lastTimestamp ||
        Object.keys(neutral).some(channel => !Number.isFinite(raw[channel]))) return false;

    if (this.#calibration) {
      this.#calibration.push(raw);
      if (this.#calibration.length === 24) {
        this.#baseline = Object.fromEntries(Object.keys(neutral).map(channel => [
          channel, this.#calibration.map(frame => frame[channel]).sort((a, b) => a - b)[12],
        ]));
        this.#calibration = null;
      }
    }

    const delta = Math.min(timestamp - this.#lastTimestamp, 1000);
    const current = this.sample(timestamp);
    const target = normalize(Object.fromEntries(Object.keys(neutral).map(channel => [
      channel, raw[channel] - this.#baseline[channel],
    ])));
    for (const channel of Object.keys(neutral)) {
      const range = limits[channel][1] - limits[channel][0];
      const distance = Math.abs(target[channel] - current[channel]) / range;
      const timeConstant = pose.has(channel) ? 62 - 45 * distance : 42 - 31 * distance;
      const weight = 1 - Math.exp(-delta / timeConstant);
      this.#filtered[channel] = current[channel] + (target[channel] - current[channel]) * weight;
    }
    this.#lastTimestamp = timestamp;
    return true;
  }

  sample(timestamp) {
    if (!Number.isFinite(timestamp)) return { ...neutral, timestamp: 0, tracked: false };
    const age = Math.max(0, timestamp - this.#lastTimestamp);
    const progress = Math.min(1, Math.max(0, (age - holdMs) / fadeMs));
    const weight = 1 - progress * progress * (3 - 2 * progress);
    return {
      ...Object.fromEntries(Object.keys(neutral).map(channel => [channel, this.#filtered[channel] * weight])),
      timestamp, tracked: age <= holdMs,
    };
  }
}

const defaultVisionRoot = new URL('./local/vision/', import.meta.url);

export async function createLocalFaceLandmarker(root = defaultVisionRoot) {
  const base = new URL(root, import.meta.url);
  if (base.origin !== location.origin) throw new Error('La ressource de suivi doit être hébergée sur la même origine.');
  const packageUrl = new URL('../node_modules/@mediapipe/tasks-vision/', import.meta.url);
  const { FaceLandmarker, FilesetResolver } = await import(new URL('vision_bundle.mjs', packageUrl).href);
  const runtime = await FilesetResolver.forVisionTasks(new URL('wasm', packageUrl).href);
  return FaceLandmarker.createFromOptions(runtime, {
    baseOptions: { modelAssetPath: new URL('face_landmarker.task', base).href, delegate: 'CPU' },
    runningMode: 'VIDEO', numFaces: 1, outputFaceBlendshapes: true,
    outputFacialTransformationMatrixes: true,
  });
}

export async function openCamera(video) {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error('La webcam exige localhost ou une origine sécurisée.');
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: false, video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
  });
  video.srcObject = stream;
  try {
    await video.play();
    return stream;
  } catch (error) {
    closeCamera(video);
    throw error;
  }
}

export function closeCamera(video) {
  video.srcObject?.getTracks().forEach(track => track.stop());
  video.srcObject = null;
}
