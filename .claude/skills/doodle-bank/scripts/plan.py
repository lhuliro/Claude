#!/usr/bin/env python3
"""Plan which doodle appears on which spoken word.

Usage: plan.py transcript.json --bank "My Doodles/doodles-coloured" [--fallback "My Doodles/doodles"] --out plan.json
Rules (from the Doodle Bank guide): one doodle per spoken idea, about one every 4-6 s, ~2 s each,
one on screen at a time, no repeat of the same doodle within 12 s. Prints a table to review first.
"""
import argparse, json, re
from pathlib import Path

from count_words import stem


def norm(w):
    return stem(re.sub(r"[^a-z']", "", w.lower().replace("’", "'")).strip("'"))


def load_bank(folders):
    bank = {}
    for folder in folders:
        folder = Path(folder)
        meta = {d["name"]: d for d in json.loads((folder / "bank.json").read_text())} if (folder / "bank.json").exists() else {}
        for f in sorted(folder.glob("*.png")):
            if f.name == "contact-sheet.png" or f.stem in bank:
                continue
            words = meta.get(f.stem, {}).get("words", [])
            bank[f.stem] = {"file": str(f.resolve()), "keys": {norm(w) for w in words + f.stem.split("-") if norm(w)}}
    return bank


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("--bank", required=True)
    ap.add_argument("--fallback", default=None, help="plain doodles used when no coloured one exists")
    ap.add_argument("--out", required=True)
    ap.add_argument("--every", type=float, default=4.5, help="minimum seconds between doodles")
    ap.add_argument("--hold", type=float, default=2.0, help="seconds each doodle stays")
    ap.add_argument("--no-repeat", type=float, default=12.0)
    a = ap.parse_args()
    words = json.loads(Path(a.transcript).read_text())["words"]
    bank = load_bank([a.bank] + ([a.fallback] if a.fallback else []))
    index = {}
    for name, d in bank.items():
        for k in d["keys"]:
            index.setdefault(k, name)
    plan, last, used = [], -1e9, {}
    for i, w in enumerate(words):
        if "start" not in w:
            continue
        name = index.get(norm(w["word"]))
        if not name or w["start"] - last < a.every or w["start"] - used.get(name, -1e9) < a.no_repeat:
            continue
        t = max(0.0, w["start"] - 0.1)
        said = " ".join(x["word"] for x in words[max(0, i - 3): i + 4])
        plan.append({"time": round(t, 2), "end": round(t + a.hold, 2), "word": w["word"], "said": said,
                     "doodle": name, "file": bank[name]["file"]})
        last, used[name] = t, t
    Path(a.out).write_text(json.dumps(plan, indent=1))
    print("| time | what you say | doodle |\n|---|---|---|")
    for p in plan:
        m, s = divmod(p["time"], 60)
        print(f"| {int(m)}:{s:04.1f} | …{p['said']}… | {p['doodle']} |")
    print(f"\n{len(plan)} doodles planned -> {a.out}. Edit the JSON (swap 'doodle'/'file', move 'time') before rendering.")


if __name__ == "__main__":
    main()
