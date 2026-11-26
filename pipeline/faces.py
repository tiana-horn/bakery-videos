"""Keep the brand faceless: spot clips that show a person's face.

Uses OpenCV's built-in face detectors (frontal and side-on), which ship inside the
opencv-python-headless wheel, so nothing extra is downloaded. Install the pinned version:
  python3 -m pip install "opencv-python-headless==4.10.0.84"

It is a filter, not a guarantee: a face seen from far away or turned away can slip through,
so every video is still looked at before it is approved.
"""
import subprocess
import tempfile
from pathlib import Path

try:
    import cv2
except ImportError:          # the pipeline still runs, it just can't check for faces
    cv2 = None

_detectors = None


def available():
    return cv2 is not None


def _load():
    global _detectors
    if _detectors is None:
        base = Path(cv2.data.haarcascades)
        _detectors = [cv2.CascadeClassifier(str(base / n)) for n in
                      ("haarcascade_frontalface_default.xml", "haarcascade_frontalface_alt2.xml",
                       "haarcascade_profileface.xml")]
    return _detectors


def image_has_face(path, min_frac=0.04):
    """True if the image shows a face at least min_frac of the image's shorter side."""
    img = cv2.imread(str(path))
    if img is None:
        return False
    h, w = img.shape[:2]
    scale = 1080 / max(h, w) if max(h, w) > 1080 else 1.0
    if scale != 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    side = int(min(gray.shape[:2]) * min_frac)
    for i, det in enumerate(_load()):
        imgs = [gray, cv2.flip(gray, 1)] if i == 2 else [gray]   # profile model only sees one side
        for g in imgs:
            # minNeighbors 5 keeps flour, dough and steam from reading as faces
            if len(det.detectMultiScale(g, scaleFactor=1.1, minNeighbors=5, minSize=(side, side))):
                return True
    return False


def video_has_face(mp4, start=0.0, seconds=7.0, samples=6):
    """Check frames spread across the part of the clip the video uses."""
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(samples):
            t = start + seconds * (i + 0.5) / samples
            out = Path(tmp) / f"f{i}.jpg"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(mp4),
                            "-frames:v", "1", str(out)], check=False)
            if out.exists() and image_has_face(out):
                return True
    return False


def frame_is_poor(path, min_brightness=45, min_sharpness=12):
    """True if a frame is too dark or too blurry to read as a baking clip."""
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        return False
    img = cv2.resize(img, (540, int(540 * img.shape[0] / img.shape[1])))
    return img.mean() < min_brightness or cv2.Laplacian(img, cv2.CV_64F).var() < min_sharpness


def video_is_poor(mp4, start=0.0, seconds=7.0, samples=4):
    """True if most sampled frames in the used part of the clip are dark or blurry."""
    poor = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(samples):
            t = start + seconds * (i + 0.5) / samples
            out = Path(tmp) / f"q{i}.jpg"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(mp4),
                            "-frames:v", "1", str(out)], check=False)
            poor += out.exists() and frame_is_poor(out)
    return poor > samples // 2
