"""Install the pinned MediaPipe model for local browser inference."""
import hashlib
from pathlib import Path
import tempfile
from urllib.request import urlopen

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
)
EXPECTED_SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
EXPECTED_SIZE = 3758596
MODEL_PATH = Path(__file__).resolve().parents[1] / "studio/local/vision/face_landmarker.task"


def verify(model):
    return len(model) == EXPECTED_SIZE and hashlib.sha256(model).hexdigest() == EXPECTED_SHA256


def main():
    if MODEL_PATH.is_file() and verify(MODEL_PATH.read_bytes()):
        print("Modèle local vérifié.")
        return 0

    with urlopen(MODEL_URL, timeout=30) as response:
        data = response.read(EXPECTED_SIZE + 1)

    if not verify(data):
        raise SystemExit("La taille ou le SHA-256 du modèle ne correspond pas à la version épinglée.")

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=MODEL_PATH.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            pending.replace(MODEL_PATH)
        finally:
            pending.unlink(missing_ok=True)
    print("Modèle local installé et vérifié.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
