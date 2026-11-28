const formats = ['video/webm;codecs=vp8,opus', 'video/webm;codecs=vp9,opus', 'video/webm'];

function stopTracks(stream) {
  stream.getTracks().forEach(track => track.stop());
}

export function recordCanvas(canvas, microphone, onComplete, onError) {
  const media = canvas.captureStream(30);
  const stream = new MediaStream([...media.getVideoTracks(), ...microphone.getAudioTracks()]);
  const chunks = [];
  let recorder;
  try {
    const mimeType = formats.find(format => MediaRecorder.isTypeSupported(format));
    if (!mimeType) throw new Error('L’encodage WebM vidéo et audio est indisponible.');
    recorder = new MediaRecorder(stream, { mimeType, videoBitsPerSecond: 5_000_000 });
    recorder.addEventListener('dataavailable', event => {
      if (event.data.size) chunks.push(event.data);
    });
    let failed = false;
    recorder.addEventListener('error', event => {
      failed = true;
      onError(event.error ?? new Error('L’encodage a été interrompu.'));
    });
    recorder.addEventListener('stop', () => {
      stopTracks(stream);
      if (failed) return;
      const blob = new Blob(chunks, { type: recorder.mimeType });
      if (blob.size) onComplete(blob);
      else onError(new Error('Enregistrement vide.'));
    });
    recorder.start(1000);
  } catch (error) {
    stopTracks(stream);
    throw error;
  }
  return () => {
    if (recorder.state !== 'inactive') recorder.stop();
  };
}

export function bindRecording(canvas, button, download, status) {
  let allowed = false;
  let phase = 'idle';
  let stop;
  let objectUrl;
  let disposed = false;

  function refresh() {
    button.disabled = !allowed || phase === 'opening' || phase === 'finishing';
    button.textContent = phase === 'recording' ? 'Terminer l’enregistrement' : 'Enregistrer avec le micro';
  }

  function finish() {
    if (phase !== 'recording') return;
    phase = 'finishing';
    status.textContent = 'Finalisation de la vidéo…';
    refresh();
    stop();
  }

  function clearDownload() {
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = undefined;
    download.removeAttribute('href');
    download.hidden = true;
  }

  function failure(error) {
    phase = 'idle';
    status.textContent = 'Enregistrement indisponible · ' + error.message;
    refresh();
  }

  button.addEventListener('click', async () => {
    if (phase === 'recording') {
      finish();
      return;
    }
    if (!allowed || phase !== 'idle') return;
    phase = 'opening';
    status.textContent = 'Autorisation du micro…';
    refresh();

    let microphone;
    try {
      microphone = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
      if (!allowed || disposed) {
        stopTracks(microphone);
        phase = 'idle';
        status.textContent = 'Enregistrement annulé.';
        refresh();
        return;
      }
      stop = recordCanvas(canvas, microphone, blob => {
        phase = 'idle';
        if (!disposed) {
          clearDownload();
          objectUrl = URL.createObjectURL(blob);
          download.href = objectUrl;
          download.hidden = false;
          status.textContent = 'Vidéo prête à enregistrer sur cet appareil.';
        }
        refresh();
      }, failure);
      for (const track of microphone.getAudioTracks()) {
        track.addEventListener('ended', finish, { once: true });
      }
      clearDownload();
      phase = 'recording';
      status.textContent = 'Enregistrement local en cours…';
      refresh();
    } catch (error) {
      if (microphone) stopTracks(microphone);
      failure(error);
    }
  });

  return {
    setAllowed(value) {
      allowed = value;
      if (!allowed) finish();
      refresh();
    },
    dispose() {
      disposed = true;
      this.setAllowed(false);
      clearDownload();
    },
  };
}
