#!/usr/bin/env python3
""""Copy me" reel effects, driven by a JSON timeline. Run with the seg venv python:

  ~/.cache/doodle-bank/seg-venv/bin/python effects.py render spec.json
  ~/.cache/doodle-bank/seg-venv/bin/python effects.py find-snaps video.mp4     # finger clicks / claps -> times

spec.json:
{
  "input": "reel.mp4", "output": "reel-fx.mp4",
  "effects": [
    {"type": "bw", "start": 19.5, "end": 21.0},
    {"type": "background", "start": 24.0, "end": 27.2,
     "colours": [[24.0, "#E9A3B8"], [24.5, "#86A8D0"], [25.5, "#A98BC9"], [26.5, "#C4704F"]]},
    {"type": "strip", "start": 31.0, "end": 38.0, "stop": 37.0, "images": ["thumbs/*.jpg"], "y": 0.72},
    {"type": "orbit", "start": 38.0, "end": 42.0, "images": ["thumbs/*.jpg"], "turns": 1.0},
    {"type": "scatter", "start": 46.0, "end": 51.5, "images": ["My Doodles/doodles-coloured/*.png"], "count": 40},
    {"type": "sticker", "start": 53.0, "end": 55.0, "image": "bubble.png", "x": 0.3, "y": 0.45, "width": 0.4}
  ]
}
Times are seconds in the source video. "images" accept globs.
"""
import glob, json, math, random, subprocess, sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))


def hex_bgr(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (4, 2, 0)], np.float32)


def load_images(patterns, limit=80):
    files = []
    for p in patterns if isinstance(patterns, list) else [patterns]:
        files += sorted(glob.glob(p))
    out = []
    for f in files[:limit]:
        im = cv2.imread(f, cv2.IMREAD_UNCHANGED)
        if im is None:
            continue
        if im.ndim == 2:
            im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
        elif im.shape[2] == 3:
            im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
        out.append(im)
    if not out:
        raise SystemExit(f"no images matched {patterns}")
    return out


def card(im, width, radius=0.08, border=0.035):
    """Reel thumbnail as a rounded card with a white border."""
    h = int(width * 16 / 9)
    src = im[..., :3]
    sh, sw = src.shape[:2]
    s = max(width / sw, h / sh)
    src = cv2.resize(src, (int(sw * s) + 1, int(sh * s) + 1), interpolation=cv2.INTER_AREA)
    y0, x0 = (src.shape[0] - h) // 2, (src.shape[1] - width) // 2
    src = src[y0:y0 + h, x0:x0 + width]
    b = max(2, int(width * border))
    out = np.full((h + 2 * b, width + 2 * b, 4), 255, np.uint8)
    out[b:b + h, b:b + width, :3] = src
    r = int(width * radius)
    mask = np.zeros(out.shape[:2], np.uint8)
    cv2.rectangle(mask, (r, 0), (out.shape[1] - r, out.shape[0]), 255, -1)
    cv2.rectangle(mask, (0, r), (out.shape[1], out.shape[0] - r), 255, -1)
    for cx, cy in ((r, r), (out.shape[1] - r, r), (r, out.shape[0] - r), (out.shape[1] - r, out.shape[0] - r)):
        cv2.circle(mask, (cx, cy), r, 255, -1, cv2.LINE_AA)
    out[..., 3] = mask
    return out


def paste(frame, im, cx, cy, scale=1.0, opacity=1.0):
    if scale <= 0.02 or opacity <= 0.01:
        return
    if abs(scale - 1) > 0.01:
        im = cv2.resize(im, (max(1, int(im.shape[1] * scale)), max(1, int(im.shape[0] * scale))), interpolation=cv2.INTER_AREA)
    h, w = im.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    fx0, fy0 = max(x0, 0), max(y0, 0)
    fx1, fy1 = min(x0 + w, frame.shape[1]), min(y0 + h, frame.shape[0])
    if fx1 <= fx0 or fy1 <= fy0:
        return
    part = im[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    a = part[..., 3:4].astype(np.float32) / 255 * opacity
    roi = frame[fy0:fy1, fx0:fx1]
    roi[:] = (roi * (1 - a) + part[..., :3] * a).astype(np.uint8)


def pop(t, t0, t1, d=0.18):
    """Scale for a pop-in at t0 and shrink-out at t1 (slight overshoot)."""
    if t < t0 or t > t1:
        return 0.0
    if t - t0 < d:
        x = (t - t0) / d
        return 1.08 * math.sin(x * math.pi / 2) if x < 0.85 else 1.0 + 0.08 * (1 - x) / 0.15
    if t1 - t < d * 0.7:
        return max(0.0, (t1 - t) / (d * 0.7))
    return 1.0


class Ctx:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.person = None
        self.face = None
        self.ema = None

    def update_masks(self, frame):
        from segment import masks
        p, f = masks(frame)
        self.ema = p if self.ema is None else 0.6 * p + 0.4 * self.ema   # calm flicker between frames
        self.person = cv2.GaussianBlur(self.ema, (5, 5), 0)
        ys, xs = np.where(f > 0.6)
        if len(xs) > 100:
            self.face = (float(np.median(xs)), float(ys.min()), float(xs.max() - xs.min()), float(ys.max() - ys.min()))


def prepare(effects, W, H):
    for e in effects:
        t = e["type"]
        if t in ("strip", "orbit"):
            w = int(W * (0.19 if t == "strip" else 0.12))
            e["_cards"] = [card(im, w) for im in load_images(e["images"], 20)]
        elif t == "scatter":
            e["_imgs"] = load_images(e["images"], 120)
        elif t == "sticker":
            im = load_images(e["image"], 1)[0]
            w = int(W * e.get("width", 0.3))
            e["_img"] = cv2.resize(im, (w, int(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)
        elif t == "background":
            e["colours"] = sorted([(float(a), hex_bgr(c)) for a, c in e["colours"]], key=lambda x: x[0])


def scatter_layout(e, ctx, rng):
    W, H = ctx.W, ctx.H
    avoid = (ctx.person > 0.3).astype(np.uint8) if ctx.person is not None else np.zeros((H, W), np.uint8)
    avoid = cv2.dilate(avoid, np.ones((int(W * 0.03) | 1,) * 2, np.uint8))
    spots, tries = [], 0
    n = int(e.get("count", 40))
    while len(spots) < n and tries < 6000:
        tries += 1
        im = e["_imgs"][len(spots) % len(e["_imgs"])]
        size = W * rng.uniform(0.07, 0.115)
        s = size / max(im.shape[:2])
        w, h = im.shape[1] * s, im.shape[0] * s
        x, y = rng.uniform(w / 2, W - w / 2), rng.uniform(H * 0.05 + h / 2, H * 0.95 - h / 2)
        box = avoid[int(y - h / 2):int(y + h / 2), int(x - w / 2):int(x + w / 2)]
        if box.size and box.mean() > 0.04:
            continue
        if any(abs(x - sx) < (w + sw) / 2 * 0.9 and abs(y - sy) < (h + sh) / 2 * 0.9 for sx, sy, sw, sh, *_ in spots):
            continue
        spots.append((x, y, w, h, s, len(spots) % len(e["_imgs"])))
    rng.shuffle(spots)
    stagger = e.get("stagger", min(0.08, (e["end"] - e["start"]) * 0.4 / max(len(spots), 1)))
    e["_spots"] = [(x, y, s, i, e["start"] + k * stagger) for k, (x, y, w, h, s, i) in enumerate(spots)]


def apply(frame, t, effects, ctx, rng):
    W, H = ctx.W, ctx.H
    active = [e for e in effects if e["start"] <= t <= e["end"]]
    if any(e["type"] in ("background", "scatter", "orbit") for e in active):
        ctx.update_masks(frame)
    base = frame
    for e in active:
        if e["type"] == "background":
            col = [c for a, c in e["colours"] if a <= t]
            if col:
                m = ctx.person[..., None]
                base = (base * m + col[-1] * (1 - m)).astype(np.uint8)
    person_layer = base.copy()
    for e in active:
        typ = e["type"]
        if typ == "bw":
            g = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
            base = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
            person_layer = base.copy()
        elif typ == "strip":
            cards = e["_cards"]
            cw = cards[0].shape[1]
            gap = int(W * 0.025)
            speed = e.get("speed", 0.22) * W
            tt = min(t, e.get("stop", e["end"])) - e["start"]
            y = H * e.get("y", 0.72)
            total = len(cards) * (cw + gap)
            off = W - speed * tt
            for k, c in enumerate(cards):
                x = (off + k * (cw + gap)) % total - cw
                paste(base, c, x + cw / 2, y, pop(t, e["start"] + k * 0.03, e["end"]))
        elif typ == "orbit":
            if ctx.face:
                cx, top, fw, fh = ctx.face
                cy = top + fh * 0.15
            else:
                cx, cy, fw = W / 2, H * 0.2, W * 0.2
            rx, ry = max(fw * 1.6, W * 0.3), H * 0.035
            n = len(e["_cards"])
            dur = e["end"] - e["start"]
            spin = 2 * math.pi * e.get("turns", 1.0) * (t - e["start"]) / max(dur, 0.1)
            rise = min(1.0, (t - e["start"]) / 0.6)
            placed = []
            for k, c in enumerate(e["_cards"]):
                ang = spin + 2 * math.pi * k / n
                depth = math.sin(ang)
                x = cx + rx * math.cos(ang)
                y = (cy - ry * depth) * rise + H * 0.85 * (1 - rise)
                sc = (0.75 + 0.25 * (depth + 1) / 2) * pop(t, e["start"], e["end"])
                placed.append((depth, c, x, y, sc))
            back = [p for p in placed if p[0] < 0]
            for _, c, x, y, sc in back:
                paste(base, c, x, y, sc)
            if back and ctx.person is not None:   # cards behind the head go behind her
                m = ctx.person[..., None]
                base = (person_layer * m + base * (1 - m)).astype(np.uint8)
            for depth, c, x, y, sc in placed:
                if depth >= 0:
                    paste(base, c, x, y, sc)
        elif typ == "scatter":
            if "_spots" not in e:
                scatter_layout(e, ctx, rng)
            for x, y, s, i, t0 in e["_spots"]:
                paste(base, e["_imgs"][i], x, y, s * pop(t, t0, e["end"]))
        elif typ == "sticker":
            paste(base, e["_img"], W * e.get("x", 0.5), H * e.get("y", 0.5), pop(t, e["start"], e["end"]))
    return base


def render(spec_path):
    spec = json.loads(Path(spec_path).read_text())
    base_dir = Path(spec_path).resolve().parent
    src = str((base_dir / spec["input"]).resolve()) if not Path(spec["input"]).is_absolute() else spec["input"]
    dst = str((base_dir / spec["output"]).resolve()) if not Path(spec["output"]).is_absolute() else spec["output"]
    for e in spec["effects"]:
        for key in ("images", "image"):
            if key in e:
                v = e[key] if isinstance(e[key], list) else [e[key]]
                e[key] = [p if Path(p).is_absolute() else str(base_dir / p) for p in v]
    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    prepare(spec["effects"], W, H)
    ctx, rng = Ctx(W, H), random.Random(spec.get("seed", 7))
    enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", f"{fps}", "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264",
                            "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                            "-shortest", "-movflags", "+faststart", dst], stdin=subprocess.PIPE)
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = i / fps
        enc.stdin.write(apply(frame, t, spec["effects"], ctx, rng).tobytes())
        i += 1
    enc.stdin.close()
    enc.wait()
    print(f"rendered {i} frames with {len(spec['effects'])} effects -> {dst}")


def find_snaps(video, top=12):
    """Candidate finger snaps / claps: sudden bursts of bright (>3 kHz) sound.
    Candidates only - confirm each by looking at the frame (hand) before using it."""
    sr, n, hop = 32000, 512, 160
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", video, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    frames = np.lib.stride_tricks.sliding_window_view(x, n)[::hop] * np.hanning(n)
    spec = np.abs(np.fft.rfft(frames, axis=1))
    f = np.fft.rfftfreq(n, 1 / sr)
    hi, lo = spec[:, f > 3000], spec[:, (f > 100) & (f < 1500)]
    flux = np.r_[0, np.maximum(0, np.diff(np.log1p(hi), axis=0)).sum(1)]
    score = flux * np.clip(hi.sum(1) / (lo.sum(1) + 1e-3), 0, 4)
    base = np.median(score) + 1e-6
    peaks = [i for i in range(3, len(score) - 3) if score[i] == score[i - 3:i + 4].max()]
    peaks.sort(key=lambda i: -score[i])
    picked = []
    for i in peaks:
        if all(abs(i - j) > 40 for j in picked):
            picked.append(i)
        if len(picked) >= top:
            break
    print("sharp bright sounds (snap/clap CANDIDATES - check the frames), strongest first:")
    for i in picked:
        print(f"  {i * hop / sr:6.2f}s  strength {score[i] / base:.0f}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "render":
        render(sys.argv[2])
    elif len(sys.argv) >= 3 and sys.argv[1] == "find-snaps":
        find_snaps(sys.argv[2])
    else:
        print(__doc__)
