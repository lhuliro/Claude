#!/usr/bin/env python3
"""Turn groups.json into printable A4 drawing sheets (one PDF) plus a PNG preview of page 1.

groups.json: [{"name": "clock", "words": ["time", "minutes", "hours"], "count": 25}, ...]
Usage: make_sheet.py groups.json --out "My Doodles/doodle-sheets.pdf" [--title "My words, drawn"] [--skip clock,heart]
"""
import argparse, json, subprocess, sys
from pathlib import Path

from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout as L


def draw_page(c, groups, page_no, pages, title):
    H = L.PAGE_H
    c.setFillColorRGB(0, 0, 0)
    for cx, cy in L.square_centers():
        c.rect((cx - L.SQUARE / 2) * mm, (H - cy - L.SQUARE / 2) * mm, L.SQUARE * mm, L.SQUARE * mm, stroke=0, fill=1)
    c.setFillColorRGB(*L.LABEL_GREY)
    c.setFont("Helvetica", 11)
    c.drawString(20 * mm, (H - 25) * mm, title)
    c.drawRightString(190 * mm, (H - 25) * mm, f"page {page_no} of {pages}")
    c.setFont("Helvetica", 7)
    c.drawString(20 * mm, (H - 30) * mm, "Fine black felt-tip. One simple drawing a box. Leave a box blank to skip it. Print at 100%.")
    for i, g in enumerate(groups):
        x, y, w, h = L.box_rect(i)
        c.setStrokeColorRGB(*L.BORDER_GREY)
        c.setLineWidth(0.6)
        c.roundRect(x * mm, (H - y - h) * mm, w * mm, h * mm, 2 * mm, stroke=1, fill=0)
        c.setFillColorRGB(*L.LABEL_GREY)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString((x + 2.5) * mm, (H - y - 5) * mm, g["name"])
        words = ", ".join(g.get("words", [])[:4])
        if words:
            c.setFillColorRGB(*L.WORDS_GREY)
            c.setFont("Helvetica", 6)
            c.drawString((x + 2.5) * mm, (H - y - 8.5) * mm, words[:48])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("groups")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="My words, drawn")
    ap.add_argument("--skip", default="", help="comma-separated names already drawn")
    a = ap.parse_args()
    groups = json.loads(Path(a.groups).read_text())
    skip = {s.strip() for s in a.skip.split(",") if s.strip()}
    groups = [g for g in groups if g["name"] not in skip]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pages = (len(groups) + L.PER_PAGE - 1) // L.PER_PAGE
    c = canvas.Canvas(str(out), pagesize=(L.PAGE_W * mm, L.PAGE_H * mm))
    c.setTitle(a.title)
    for p in range(pages):
        draw_page(c, groups[p * L.PER_PAGE:(p + 1) * L.PER_PAGE], p + 1, pages, a.title)
        c.showPage()
    c.save()
    order = out.with_suffix(".order.json")
    order.write_text(json.dumps(groups, indent=2))
    preview = out.with_suffix("")
    subprocess.run(["pdftoppm", "-r", "50", "-png", "-f", "1", "-l", "1", "-singlefile", str(out), str(preview)], check=False)
    print(f"{len(groups)} boxes on {pages} page(s) -> {out}")
    print(f"box order (needed by cut_doodles.py) -> {order}")
    print(f"preview of page 1 -> {preview}.png")


if __name__ == "__main__":
    main()
