#!/usr/bin/env python3
"""Colour doodles in with brand colours: black line kept, solid colour behind it, nudged off the line.

Usage: colour_doodles.py "My Doodles/doodles" --out "My Doodles/doodles-coloured" \
          --colours "#985C45,#D8C7B0,#F3E8DC" [--plain arrow,tick,star] [--assign heart=#985C45]
Shapes with no closed inside (arrows, ticks, underlines) stay as plain lines automatically.
"""
import argparse, hashlib, json, shutil, sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cut_doodles import contact_sheet

PLAIN_WORDS = ("arrow", "tick", "star", "check", "underline", "line", "squiggle", "spark", "dash", "cross", "mark")


def hex_bgr(h):
    h = h.strip().lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (4, 2, 0))


def fill_mask(alpha):
    """Inside of the drawing (everything not reachable from the outside), lines included."""
    line = (alpha > 100).astype(np.uint8)
    closed = cv2.morphologyEx(line, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    closed = cv2.dilate(closed, np.ones((3, 3), np.uint8))
    pad = cv2.copyMakeBorder(closed, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=0)
    flood = pad.copy()
    cv2.floodFill(flood, np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8), (0, 0), 2)
    inside = (flood != 2)[2:-2, 2:-2]
    interior = inside & (line == 0)
    return inside, interior.sum() / max(line.sum(), 1)


def colour_one(rgba, colour, nudge):
    alpha = rgba[..., 3]
    inside, ratio = fill_mask(alpha)
    if ratio < 0.6:            # hardly any enclosed space: arrow, tick, star outline that is not closed
        return None
    h, w = alpha.shape
    dx, dy = nudge
    out = np.zeros((h + abs(dy), w + abs(dx), 4), np.uint8)
    fx, fy = max(dx, 0), max(dy, 0)
    lx, ly = max(-dx, 0), max(-dy, 0)
    fill = cv2.GaussianBlur(inside.astype(np.float32), (3, 3), 0)
    out[fy:fy + h, fx:fx + w, :3] = colour
    out[fy:fy + h, fx:fx + w, 3] = (fill * 255).astype(np.uint8)
    a = alpha[..., None].astype(np.float32) / 255
    region = out[ly:ly + h, lx:lx + w].astype(np.float32)
    rgb = region[..., :3] * (1 - a) + rgba[..., :3].astype(np.float32) * a
    al = np.maximum(region[..., 3:4], alpha[..., None].astype(np.float32))
    out[ly:ly + h, lx:lx + w] = np.concatenate([rgb, al], -1).astype(np.uint8)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", required=True)
    ap.add_argument("--colours", required=True, help="comma-separated hex brand colours")
    ap.add_argument("--plain", default="", help="names to keep as plain lines")
    ap.add_argument("--assign", default="", help="name=#hex pairs, comma-separated")
    ap.add_argument("--nudge", type=float, default=0.035, help="offset as a share of the doodle size")
    a = ap.parse_args()
    src, out = Path(a.src), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    colours = [c for c in a.colours.split(",") if c.strip()]
    plain = {p.strip() for p in a.plain.split(",") if p.strip()}
    assign = dict(kv.split("=") for kv in a.assign.split(",") if "=" in kv)
    bank_path = src / "bank.json"
    bank = {d["name"]: d for d in json.loads(bank_path.read_text())} if bank_path.exists() else {}
    made, kept = [], []
    for f in sorted(src.glob("*.png")):
        if f.name == "contact-sheet.png":
            continue
        name = f.stem
        rgba = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
        result = None
        if name not in plain and not any(w in name for w in PLAIN_WORDS):
            pick = assign.get(name) or colours[int(hashlib.md5(name.encode()).hexdigest(), 16) % len(colours)]
            n = max(2, int(round(max(rgba.shape[:2]) * a.nudge)))
            result = colour_one(rgba, hex_bgr(pick), (n, n))
        target = out / f.name
        if result is None:
            shutil.copy(f, target)
            kept.append(name)
        else:
            cv2.imwrite(str(target), result)
            made.append(name)
        if name in bank:
            bank[name]["coloured"] = result is not None
    if bank:
        (out / "bank.json").write_text(json.dumps(sorted(bank.values(), key=lambda d: d["name"]), indent=2))
    contact_sheet(sorted(p for p in out.glob("*.png") if p.name != "contact-sheet.png"), out / "contact-sheet.png")
    print(f"coloured {len(made)}, kept as plain line {len(kept)}: {', '.join(kept) or 'none'}")
    print(f"sheet -> {out / 'contact-sheet.png'}")


if __name__ == "__main__":
    main()
