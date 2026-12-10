#!/usr/bin/env bash
# One-time (per session) setup for the doodle-bank skill. Idempotent; ~1 min cold, <1 s warm.
#   - Python packages: opencv, reportlab, pillow, numpy
#   - WhisperX speech-to-text (borrowed from the watch skill) + NLTK data for word timing
#   - A Python 3.12 venv with MediaPipe + person-cutout model (only for background effects)
set -u
STATE="$HOME/.cache/doodle-bank"; mkdir -p "$STATE"
[ -f "$STATE/ready" ] && [ "${1:-}" != "--force" ] && { echo "doodle-bank ready"; exit 0; }
log() { echo "[doodle-bank] $*"; }
PIP="python3 -m pip install -q --disable-pip-version-check"
python3 -m pip install --help 2>/dev/null | grep -q -- --break-system-packages && PIP="$PIP --break-system-packages"

python3 -c "import cv2, reportlab, PIL, numpy" 2>/dev/null || { log "installing opencv, reportlab, pillow"; $PIP opencv-python-headless reportlab pillow numpy || exit 1; }
ldconfig -p 2>/dev/null | grep -q libEGL.so.1 || apt-get install -y -qq libegl1 libgles2 >/dev/null 2>&1 || (apt-get update -qq && apt-get install -y -qq libegl1 libgles2) >/dev/null 2>&1
command -v ffmpeg >/dev/null || { log "ffmpeg missing"; apt-get install -y -qq ffmpeg poppler-utils >/dev/null || exit 1; }
command -v pdftoppm >/dev/null || apt-get install -y -qq poppler-utils >/dev/null

# WhisperX via the watch skill (any install location)
if [ ! -x "$HOME/.cache/watch/whisperx-venv/bin/whisperx" ]; then
  BOOT=$(ls -d "${CLAUDE_PROJECT_DIR:-.}"/.claude/skills/watch/scripts/cloud-bootstrap.sh \
               "$HOME"/.claude/skills/*/watch/scripts/cloud-bootstrap.sh \
               "$HOME"/.claude/skills/synced/*/watch/scripts/cloud-bootstrap.sh 2>/dev/null | head -1)
  if [ -n "$BOOT" ]; then log "installing WhisperX via watch skill"; bash "$BOOT" | tail -1
  else log "watch skill not found: transcription of videos unavailable (text/captions still work)"; fi
fi
if [ -x "$HOME/.cache/watch/whisperx-venv/bin/python" ] && [ ! -d "$HOME/nltk_data/tokenizers/punkt_tab" ]; then
  log "fetching NLTK sentence data (word timing)"
  "$HOME/.cache/watch/whisperx-venv/bin/python" -c "
import nltk
try:
    import nltk.pathsec as p; p.ALLOW_PROXIED_FETCH = True
except Exception: pass
nltk.download('punkt_tab', quiet=True)" >/dev/null 2>&1
fi

# MediaPipe person cutout for background-colour / scatter effects
SEG="$STATE/seg-venv"
if [ ! -x "$SEG/bin/python" ] || ! "$SEG/bin/python" -c "import mediapipe, cv2" 2>/dev/null; then
  command -v uv >/dev/null || $PIP uv
  log "installing MediaPipe (person cutout)"
  uv venv -q --python 3.12 "$SEG" && uv pip install -q --python "$SEG/bin/python" mediapipe opencv-python-headless numpy || log "MediaPipe install failed: background effects unavailable"
fi
[ -f "$STATE/selfie_multiclass.tflite" ] || curl -sfL -o "$STATE/selfie_multiclass.tflite" \
  https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite \
  || log "could not download the cutout model"
date > "$STATE/ready"; log "ready"
