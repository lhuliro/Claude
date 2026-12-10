"""Person / face masks with MediaPipe's selfie multiclass model. Runs in ~/.cache/doodle-bank/seg-venv.

Classes: 0 background, 1 hair, 2 body-skin, 3 face-skin, 4 clothes, 5 others (accessories).
CLI: seg-venv/bin/python segment.py faces img1.jpg img2.jpg  -> JSON list of [x, y, w, h] or null
"""
import json, sys
from pathlib import Path

import cv2
import numpy as np

MODEL = Path.home() / ".cache/doodle-bank/selfie_multiclass.tflite"
_seg = None


def _segmenter():
    global _seg
    if _seg is None:
        from mediapipe.tasks.python import BaseOptions, vision
        opts = vision.ImageSegmenterOptions(base_options=BaseOptions(model_asset_path=str(MODEL)),
                                            running_mode=vision.RunningMode.IMAGE, output_confidence_masks=True)
        _seg = vision.ImageSegmenter.create_from_options(opts)
    return _seg


def masks(frame_bgr):
    """Return (person, face) float masks 0..1 at frame size."""
    import mediapipe as mp
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    res = _segmenter().segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    conf = [m.numpy_view() for m in res.confidence_masks]
    h, w = frame_bgr.shape[:2]
    person = cv2.resize(1.0 - conf[0], (w, h), interpolation=cv2.INTER_LINEAR)
    face = cv2.resize(conf[3], (w, h), interpolation=cv2.INTER_LINEAR)
    return np.clip(person, 0, 1), np.clip(face, 0, 1)


def face_box(frame_bgr):
    _, face = masks(frame_bgr)
    m = (face > 0.6).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n < 2:
        return None
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[i, cv2.CC_STAT_AREA] < 0.002 * m.size:
        return None
    x, y, w, h = (int(v) for v in stats[i, :4])
    return [x, y, w, h]


if __name__ == "__main__" and sys.argv[1:2] == ["faces"]:
    print(json.dumps([face_box(cv2.imread(p)) for p in sys.argv[2:]]))
