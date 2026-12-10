#!/usr/bin/env python3
"""Count the words a creator says most, across their transcripts.

Usage: count_words.py "My Doodles/transcripts" [--top 250] > counts.md
Writes word-counts.json next to the transcripts: [{"word", "forms", "reels", "total"}], most reels first.
Grouping words into drawable ideas ("time, minutes, hours" -> clock) is Claude's job, using this list.
"""
import argparse, json, re
from collections import Counter, defaultdict
from pathlib import Path

STOP = set("""a about above after again against all also am an and any are aren't as at be because been before being
below between both but by can can't cannot could couldn't did didn't do does doesn't doing don't down during each few for
from further get gets got had hadn't has hasn't have haven't having he he'd he'll he's her here here's hers herself him
himself his how how's i i'd i'll i'm i've if in into is isn't it it's its itself just let's like me more most mustn't my
myself no nor not now of off on once only or other ought our ours ourselves out over own same shan't she she'd she'll
she's should shouldn't so some such than that that's the their theirs them themselves then there there's these they
they'd they'll they're they've this those through to too under until up very was wasn't we we'd we'll we're we've were
weren't what what's when when's where where's which while who who's whom why why's will with won't would wouldn't you
you'd you'll you're you've your yours yourself yourselves um uh erm ah oh okay ok yeah yes yep gonna wanna gotta kind
sort really actually literally basically just thing things stuff know mean right well so going go goes went come came
one two three lot lots way bit little much many something anything everything nothing someone everyone want make made
take put see say said also even still maybe probably pretty quite thing guys hey hi hello""".split())
# "no", "stop", "don't" matter for doodles: keep them even though they are common
KEEP = {"no", "stop", "don't", "see", "say", "make", "want", "time", "love"}


def stem(w):
    for suf in ("ings", "ing", "ies", "ied", "es", "ed", "ly", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf in ("ies", "ied") else "")
    return w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--top", type=int, default=250)
    a = ap.parse_args()
    folder = Path(a.folder)
    total, reels, forms = Counter(), defaultdict(set), defaultdict(Counter)
    n_reels = n_words = 0
    for f in sorted(folder.glob("*.json")):
        if f.name == "word-counts.json":
            continue
        rec = json.loads(f.read_text())
        n_reels += 1
        for w in rec.get("words", []):
            tok = re.sub(r"[^a-z']", "", w["word"].lower().replace("’", "'")).strip("'")
            if not tok:
                continue
            n_words += 1
            if (tok in STOP and tok not in KEEP) or len(tok) < 2 or tok.isdigit():
                continue
            s = stem(tok)
            total[s] += 1
            reels[s].add(f.stem)
            forms[s][tok] += 1
    rows = sorted(total, key=lambda s: (-len(reels[s]), -total[s]))[: a.top]
    data = [{"word": forms[s].most_common(1)[0][0], "forms": [w for w, _ in forms[s].most_common(4)],
             "reels": len(reels[s]), "total": total[s]} for s in rows]
    (folder / "word-counts.json").write_text(json.dumps({"reels": n_reels, "words": n_words, "counts": data}, indent=1))
    print(f"{n_reels} reels, {n_words} words spoken\n")
    print("| word | forms | reels | times |\n|---|---|---|---|")
    for d in data:
        print(f"| {d['word']} | {', '.join(d['forms'])} | {d['reels']} of {n_reels} | {d['total']} |")


if __name__ == "__main__":
    main()
