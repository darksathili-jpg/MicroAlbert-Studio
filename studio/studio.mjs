import { bindRecording } from './recording.mjs';
import { createRenderer } from './renderer.mjs';
import { neutral, replayAt } from './replay.mjs';
import { closeCamera, createLocalFaceLandmarker, mediapipeExpression, openCamera, TrackingFilter } from './tracking.mjs';

const q = new URLSearchParams(location.search);
const witness = q.get('witness') === '1';
if (q.has('capture')) document.documentElement.dataset.capture = '';
const canvas = document.getElementById('portrait');
const video = document.getElementById('input');
const status = document.getElementById('status');
const replay = document.getElementById('replay');
const camera = document.getElementById('camera');
const calibrate = document.getElementById('calibrate');
const setStatus = text => { if (status.textContent !== text) status.textContent = text; };
const filter = new TrackingFilter();
const recording = bindRecording(canvas, document.getElementById('record'),
  document.getElementById('record-download'), document.getElementById('record-status'));
let renderer;
let landmarker;
let cameraRequest = 0;
let playRequest = 0;
let mode = 'idle';

function stop() {
  cancelAnimationFrame(playRequest);
  if (cameraRequest) video.cancelVideoFrameCallback(cameraRequest);
  cameraRequest = 0;
  closeCamera(video);
  filter.reset();
  mode = 'idle';
  calibrate.disabled = true;
  recording.setAllowed(false);
  replay.textContent = 'Lire le replay';
  camera.textContent = 'Activer la webcam locale';
}

function renderAt(ms, mouthCues = []) {
  const frame = replayAt(ms, mouthCues);
  renderer.draw(frame);
  return frame;
}

async function measure({ warmMs = 10000, sampleMs = 60000 }) {
  stop();
  const intervalsMs = [], drawSubmitMs = [];
  await new Promise(resolve => {
    let started, previous;
    function tick(now) {
      started ??= now;
      previous ??= now;
      const elapsed = now - started;
      const begin = performance.now();
      renderAt(elapsed % 60000);
      const submitted = performance.now();
      if (elapsed >= warmMs && previous < now) {
        intervalsMs.push(now - previous);
        drawSubmitMs.push(submitted - begin);
      }
      previous = now;
      if (elapsed < warmMs + sampleMs) requestAnimationFrame(tick);
      else resolve();
    }
    requestAnimationFrame(tick);
  });
  return { warmMs, sampleMs, intervalsMs, drawSubmitMs };
}

function scheduleInference() {
  cameraRequest = video.requestVideoFrameCallback((timestamp, metadata) => {
    if (mode !== 'camera') return;
    try {
      const result = landmarker.detectForVideo(video, timestamp);
      filter.update(mediapipeExpression(result), timestamp);
      scheduleInference();
    } catch (error) {
      stop();
      setStatus('Suivi interrompu · ' + error.message);
    }
  });
}

function track(now) {
  if (mode !== 'camera') return;
  const frame = filter.sample(now);
  renderer.draw(frame);
  setStatus(filter.calibrating ? 'Gardez une expression neutre…' : frame.tracked ? 'Webcam locale · visage suivi' : 'Webcam locale · visage perdu');
  playRequest = requestAnimationFrame(track);
}

replay.addEventListener('click', () => {
  const shouldPlay = mode !== 'replay';
  stop();
  if (!shouldPlay) {
    setStatus(witness ? 'Témoin géométrique · en pause' : 'Replay en pause');
    return;
  }
  mode = 'replay';
  replay.textContent = 'Arrêter le replay';
  let start;
  function tick(now) {
    start ??= now;
    const frame = renderAt(now - start);
    setStatus((witness ? 'Témoin géométrique' : 'Replay synthétique') + ' · ' + frame.segment);
    if (now - start < 60000) playRequest = requestAnimationFrame(tick);
    else stop();
  }
  playRequest = requestAnimationFrame(tick);
});

camera.addEventListener('click', async () => {
  const shouldStart = mode !== 'camera';
  stop();
  if (!shouldStart) {
    setStatus('Webcam arrêtée');
    return;
  }
  camera.disabled = replay.disabled = true;
  setStatus('Ouverture de la webcam et du modèle local…');
  try {
    landmarker ??= await createLocalFaceLandmarker();
    const stream = await openCamera(video);
    stream.getVideoTracks().forEach(track => track.addEventListener('ended', () => {
      stop();
      setStatus('Webcam déconnectée');
    }, { once: true }));
    mode = 'camera';
    camera.textContent = 'Arrêter la webcam';
    calibrate.disabled = false;
    recording.setAllowed(true);
    scheduleInference();
    playRequest = requestAnimationFrame(track);
  } catch (error) {
    stop();
    setStatus('Webcam indisponible · ' + (error.name || 'Erreur') + ' · ' + error.message);
  } finally {
    camera.disabled = replay.disabled = false;
  }
});

calibrate.addEventListener('click', () => filter.startCalibration());
addEventListener('pagehide', () => {
  stop();
  recording.dispose();
  landmarker?.close();
});
try {
  renderer = await createRenderer(canvas, { engine: q.get('engine') === 'three' ? 'three' : 'pixi', witness });
  renderer.draw(neutral);
  setStatus(witness ? 'Témoin géométrique · replay de test' : 'Rig prêt · choisissez un mode');
  replay.disabled = false;
  camera.disabled = witness;
  window.microAlbert = {
    renderAt, measure, draw: frame => renderer.draw(frame), canvas, witness,
    info: { engine: renderer.engine, version: renderer.version, graphics: renderer.graphics,
      layerCount: renderer.layerCount, portraitDimensions: renderer.portraitDimensions },
  };
} catch (error) {
  setStatus('Chargement interrompu · ' + error.message);
  window.microAlbertError = error.message;
  throw error;
}
