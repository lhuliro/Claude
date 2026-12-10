#!/usr/bin/env python3
"""Cut doodles out of photos of the printed sheets.

Each photo must show one whole page with its four black corner squares. Photos are matched to
pages in the order given. Box names come from the .order.json that make_sheet.py wrote.

Usage: cut_doodles.py --order "My Doodles/doodle-sheets.order.json" --out "My Doodles/doodles" page1.jpg page2.jpg ...
Writes <name>.png (see-through), bank.json, contact-sheet.png and a short report.
"""
import argparse, json, sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout as L

PX_PER_MM = 8.0          # straightened page resolution (about 200 dpi)
INK = (30, 27, 25)       # colour given to the drawn line
LO, HI = 0.32, 0.60      # normalised brightness: <= LO is full ink, >= HI is paper


def find_corner_squares(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    cands = []
    for thr in (cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU,):
        _, bw = cv2.threshold(blur, 0, 255, thr)
        contours, _ = cv2.findContours(bw, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            area = cv2.contourArea(c)
            if area < (min(h, w) * 0.008) ** 2 or area > (min(h, w) * 0.12) ** 2:
                continue
            x, y, bw_, bh_ = cv2.boundingRect(c)
            if not 0.6 < bw_ / bh_ < 1.6:
                continue
            hull = cv2.convexHull(c)
            if area / max(cv2.contourArea(hull), 1) < 0.85:
                continue
            rect = cv2.minAreaRect(c)
            if area / max(rect[1][0] * rect[1][1], 1) < 0.80:
                continue
            m = cv2.moments(c)
            cands.append((m["m10"] / m["m00"], m["m01"] / m["m00"], area))
    if len(cands) < 4:
        raise SystemExit("could not find 4 black corner squares; retake the photo with all four squares in view")
    # keep squares of the dominant size (the four corner squares are the same size)
    areas = np.array([a for _, _, a in cands])
    pts = np.array([(x, y) for x, y, _ in cands])
    best = None
    for ref in sorted(set(areas.tolist()), reverse=True):
        sel = pts[(areas > ref * 0.45) & (areas < ref * 2.2)]
        if len(sel) < 4:
            continue
        s, d = sel.sum(1), sel[:, 0] - sel[:, 1]
        quad = np.array([sel[s.argmin()], sel[d.argmax()], sel[s.argmax()], sel[d.argmin()]])
        quad_area = cv2.contourArea(quad.astype(np.float32))
        if best is None or quad_area > best[0]:
            best = (quad_area, quad)
    if best is None or best[0] < 0.15 * h * w:
        raise SystemExit("corner squares found but they do not frame a page; retake the photo straight from above")
    return best[1].astype(np.float32)  # tl, tr, br, bl


def straighten(img):
    src = find_corner_squares(img)
    dst = np.array(L.square_centers(), dtype=np.float32) * PX_PER_MM
    M = cv2.getPerspectiveTransform(src, dst)
    size = (int(L.PAGE_W * PX_PER_MM), int(L.PAGE_H * PX_PER_MM))
    return cv2.warpPerspective(img, M, size, flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))


def ink_alpha(cell_bgr):
    gray = cv2.cvtColor(cell_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    k = max(31, (min(gray.shape) // 6) | 1)
    paper = cv2.dilate(gray, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    paper = cv2.GaussianBlur(paper, (k, k), 0)
    norm = np.clip(gray / np.maximum(paper, 1), 0, 1.2)
    alpha = np.clip((HI - norm) / (HI - LO), 0, 1)
    # drop specks: components smaller than ~0.6 mm^2
    solid = (alpha > 0.5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(solid, 8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= int(0.6 * PX_PER_MM * PX_PER_MM)
    mask = keep[lab]
    near = cv2.dilate(mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return alpha * near


def cut_cell(page, index):
    x, y, w, h = L.box_rect(index)
    pad = 2.2  # stay clear of the printed box border
    x0, y0 = int((x + pad) * PX_PER_MM), int((y + pad) * PX_PER_MM)
    x1, y1 = int((x + w - pad) * PX_PER_MM), int((y + h - pad) * PX_PER_MM)
    cell = page[y0:y1, x0:x1]
    a = ink_alpha(cell)
    ink_area = float((a > 0.5).sum())
    if ink_area < 0.004 * a.size:
        return None, ink_area / a.size
    ys, xs = np.where(a > 0.15)
    m = 6
    ya, yb = max(ys.min() - m, 0), min(ys.max() + m + 1, a.shape[0])
    xa, xb = max(xs.min() - m, 0), min(xs.max() + m + 1, a.shape[1])
    a = a[ya:yb, xa:xb]
    rgba = np.zeros((*a.shape, 4), np.uint8)
    rgba[..., :3] = INK[::-1]  # BGR
    rgba[..., 3] = (a * 255).astype(np.uint8)
    touches = ya == 0 or xa == 0 or yb == cell.shape[0] or xb == cell.shape[1]
    return (rgba, touches), ink_area / (cell.shape[0] * cell.shape[1])


def contact_sheet(files, out, cols=8, cell=160):
    if not files:
        return
    rows = (len(files) + cols - 1) // cols
    sheet = np.full((rows * (cell + 22), cols * cell, 3), 246, np.uint8)
    for i, f in enumerate(files):
        im = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
        s = (cell - 16) / max(im.shape[:2])
        im = cv2.resize(im, (max(1, int(im.shape[1] * s)), max(1, int(im.shape[0] * s))), interpolation=cv2.INTER_AREA)
        r, c = divmod(i, cols)
        oy, ox = r * (cell + 22) + (cell - im.shape[0]) // 2, c * cell + (cell - im.shape[1]) // 2
        a = im[..., 3:4] / 255.0
        roi = sheet[oy:oy + im.shape[0], ox:ox + im.shape[1]]
        roi[:] = (roi * (1 - a) + im[..., :3] * a).astype(np.uint8)
        cv2.putText(sheet, f.stem[:18], (c * cell + 6, r * (cell + 22) + cell + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (90, 90, 90), 1, cv2.LINE_AA)
    cv2.imwrite(str(out), sheet)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photos", nargs="+")
    ap.add_argument("--order", required=True, help=".order.json written by make_sheet.py")
    ap.add_argument("--out", required=True, help="output folder, e.g. 'My Doodles/doodles'")
    ap.add_argument("--first-page", type=int, default=1, help="page number of the first photo")
    a = ap.parse_args()
    groups = json.loads(Path(a.order).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "_straightened").mkdir(exist_ok=True)
    bank_path = out / "bank.json"
    bank = {d["name"]: d for d in json.loads(bank_path.read_text())} if bank_path.exists() else {}
    made, skipped, warn = [], [], []
    for p, photo in enumerate(a.photos):
        page_no = a.first_page + p
        img = cv2.imread(photo)
        if img is None:
            raise SystemExit(f"cannot read {photo}")
        page = straighten(img)
        cv2.imwrite(str(out / "_straightened" / f"page-{page_no}.jpg"), page, [cv2.IMWRITE_JPEG_QUALITY, 85])
        for i in range(L.PER_PAGE):
            gi = (page_no - 1) * L.PER_PAGE + i
            if gi >= len(groups):
                break
            g = groups[gi]
            res, cover = cut_cell(page, i)
            if res is None:
                skipped.append(g["name"])
                continue
            rgba, touches = res
            f = out / f"{g['name']}.png"
            cv2.imwrite(str(f), rgba)
            made.append(f)
            bank[g["name"]] = {"name": g["name"], "file": f.name, "words": g.get("words", []),
                               "kind": g.get("kind", "object"), "size_px": [rgba.shape[1], rgba.shape[0]]}
            if touches:
                warn.append(f"{g['name']}: drawing touches the box edge, it may be cut off")
    bank_path.write_text(json.dumps(sorted(bank.values(), key=lambda d: d["name"]), indent=2))
    contact_sheet(made, out / "contact-sheet.png")
    print(f"cut {len(made)} doodles -> {out}")
    print(f"skipped (blank): {', '.join(skipped) or 'none'}")
    for w in warn:
        print("check:", w)
    print(f"all together -> {out / 'contact-sheet.png'}  (look at it before going on)")


if __name__ == "__main__":
    main()
