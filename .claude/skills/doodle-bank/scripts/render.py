#!/usr/bin/env python3
"""Drop planned doodles into a reel: centred just under the captions, thin cream outline, never enlarged.

Usage: render.py video.mp4 plan.json --out reel-doodled.mp4 [--y 0.64] [--max-width 0.30] [--outline "#F3E8DC"]
Then it saves a still of every doodle (checks/ + check-sheet.jpg) and warns if one covers the face.
"""
import argparse, json, subprocess, tempfile
from pathlib import Path

import cv2
import numpy as np


def probe(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "json", video], capture_output=True, text=True, check=True)
    s = json.loads(out.stdout)["streams"][0]
    return s["width"], s["height"]


def hex_bgr(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (4, 2, 0))


def prepare(png, max_w, outline_bgr, folder):
    im = cv2.imread(png, cv2.IMREAD_UNCHANGED)
    if im.shape[2] == 3:
        im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
    if im.shape[1] > max_w:  # shrink only, never enlarge
        s = max_w / im.shape[1]
        im = cv2.resize(im, (int(im.shape[1] * s), int(im.shape[0] * s)), interpolation=cv2.INTER_AREA)
    r = max(3, int(round(max(im.shape[:2]) * 0.022)))
    im = cv2.copyMakeBorder(im, r + 2, r + 2, r + 2, r + 2, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    a = im[..., 3]
    ring = cv2.dilate((a > 40).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    ring = cv2.GaussianBlur(ring, (3, 3), 0).astype(np.float32) / 255
    fa = a.astype(np.float32)[..., None] / 255
    rgb = im[..., :3].astype(np.float32) * fa + np.array(outline_bgr, np.float32) * (1 - fa)
    alpha = np.maximum(a.astype(np.float32) / 255, ring)
    out = np.dstack([rgb, alpha * 255]).astype(np.uint8)
    path = Path(folder) / (Path(png).stem + ".png")
    cv2.imwrite(str(path), out)
    return str(path), out.shape[1], out.shape[0]


SEG_PY = Path.home() / ".cache/doodle-bank/seg-venv/bin/python"


def face_boxes(images):
    """Face boxes for still images, via MediaPipe in the seg venv (None where no face or no venv)."""
    if not SEG_PY.exists():
        return [None] * len(images)
    r = subprocess.run([str(SEG_PY), str(Path(__file__).with_name("segment.py")), "faces", *map(str, images)],
                       capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return [None] * len(images)


def grab(video, t):
    cap = cv2.VideoCapture(video)
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, f = cap.read()
    cap.release()
    return f if ok else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--y", type=float, default=0.64, help="vertical centre as a share of the height (captions sit above)")
    ap.add_argument("--max-width", type=float, default=0.30, help="largest doodle width as a share of the video width")
    ap.add_argument("--outline", default="#F3E8DC")
    ap.add_argument("--fade", type=float, default=0.12)
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text())
    W, H = probe(a.video)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="doodle-render-")
    inputs, chains, last = ["-i", a.video], [], "[0:v]"
    for k, p in enumerate(plan):
        path, w, h = prepare(p["file"], int(W * a.max_width), hex_bgr(a.outline), tmp)
        p["_box"] = (int((W - w) / 2), int(H * a.y - h / 2), w, h)
        dur = p["end"] - p["time"]
        inputs += ["-loop", "1", "-t", f"{dur:.3f}", "-i", path]
        f = a.fade
        chains.append(f"[{k + 1}:v]format=rgba,fade=t=in:st=0:d={f}:alpha=1,fade=t=out:st={max(dur - f, 0):.3f}:d={f}:alpha=1,"
                      f"setpts=PTS-STARTPTS+{p['time']:.3f}/TB[d{k}]")
        nxt = f"[v{k}]"
        chains.append(f"{last}[d{k}]overlay=x={p['_box'][0]}:y={p['_box'][1]}:eof_action=pass:"
                      f"enable='between(t,{p['time']:.3f},{p['end']:.3f})'{nxt}")
        last = nxt
    if not plan:
        raise SystemExit("plan is empty")
    cmd = ["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(chains), "-map", last, "-map", "0:a?",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    checks = out.parent / (out.stem + "-checks")
    checks.mkdir(exist_ok=True)
    stills, problems, srcs = [], [], []
    for p in plan:
        mid = (p["time"] + p["end"]) / 2
        src, done = grab(a.video, mid), grab(str(out), mid)
        if done is None:
            continue
        f = checks / f"{p['time']:06.2f}-{p['doodle']}.jpg"
        cv2.imwrite(str(f), done)
        sp = Path(tmp) / f"src-{len(srcs)}.jpg"
        cv2.imwrite(str(sp), src if src is not None else done)
        srcs.append((p, sp))
        stills.append(done)
    for (p, _), box in zip(srcs, face_boxes([sp for _, sp in srcs])):
        if not box:
            continue
        x, y, w, h = p["_box"]
        fx, fy, fw, fh = box
        ix = max(0, min(x + w, fx + fw) - max(x, fx))
        iy = max(0, min(y + h, fy + fh) - max(y, fy))
        if ix * iy > 0.05 * fw * fh:
            problems.append(f"{p['time']:.1f}s {p['doodle']}: covers part of the face (try --y {min(a.y + 0.08, 0.85):.2f})")
    if stills:
        th = [cv2.resize(s, (240, int(240 * s.shape[0] / s.shape[1]))) for s in stills]
        rows = [np.hstack(th[i:i + 5] + [np.zeros_like(th[0])] * (5 - len(th[i:i + 5]))) for i in range(0, len(th), 5)]
        cv2.imwrite(str(out.parent / (out.stem + "-check-sheet.jpg")), np.vstack(rows))
    print(f"rendered {len(plan)} doodles -> {out}")
    print(f"stills -> {checks}/ and {out.stem}-check-sheet.jpg (look at every one)")
    print("\n".join(problems) if problems else "no doodle covers a detected face")


if __name__ == "__main__":
    main()
