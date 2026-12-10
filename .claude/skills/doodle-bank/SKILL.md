---
name: doodle-bank
description: Build a personal "doodle bank" of hand-drawn stickers from the words you say most in your reels, then drop them into your videos on the right words, plus the "copy me" reel effects (black-and-white snap, colour background swaps behind you, scrolling strip of past reels, reels orbiting your head, doodle scatter). Use when the user says doodle bank, doodles, hand-drawn stickers, "comment doodle", doodle sheet, put doodles in my reel, or wants the @take.the.real style reel effects.
---

# Doodle bank

Method from the free guide by @take.the.real ("Your own doodle bank", the file she sends when you comment *doodle*). This skill does every computer step; the user only draws.

```
reels ──► transcribe ──► count words ──► group into ~60 drawable ideas ──► printable sheet (PDF)
                                                                               │  user draws with black felt-tip
video ◄── render doodles on the words ◄── plan (time | said | doodle) ◄── colour ◄── cut boxes ◄── photos of pages
```

## 0. Setup (once per container, ~3-5 min, idempotent)

```bash
S=$(dirname "$(find ~/.claude /home/user -path '*doodle-bank/SKILL.md' 2>/dev/null | head -1)")/scripts
bash "$S/setup.sh"          # opencv, reportlab, ffmpeg, poppler, whisperx (via the watch skill), mediapipe venv
SEG=~/.cache/doodle-bank/seg-venv/bin/python   # python for render face-check, segment.py and effects.py
```
Instagram/TikTok URLs need network access (environment network = Full, or the hosts allowed). Work folder: `My Doodles/` in the working directory (or the scratchpad, then send files with SendUserFile).

## 1. Count the words (needs 10-50 of the user's reels)

```bash
python3 "$S/transcribe.py" --out "My Doodles/transcripts" URL1 URL2 ...   # or video files / a folder / .txt scripts
python3 "$S/count_words.py" "My Doodles/transcripts" --top 150          # -> word-counts.json + table
```
Transcribing is ~20-40 s per reel on CPU. Ask the user for reel links (their profile grid) if none were given.

## 2. Group into drawable ideas  (Claude does this by hand, not a script)

Read `word-counts.json`. Merge words that would be the **same drawing** (`video, reel, clip, film` → camera; `idea, think, thought` → lightbulb). Drop words nothing could draw. Aim for ~60 groups, most-used first. Name each group by the thing to draw (`camera`, `lightbulb`, `arrow`, `heart`). **Show the list to the user and let them edit it**, then write:

```json
[{"name": "camera", "words": ["video", "reel", "clip", "film"]}, ...]
```

## 3. Printable sheet

```bash
python3 "$S/make_sheet.py" "My Doodles/groups.json" --out "My Doodles/doodle-sheets.pdf" --title "My doodle bank"
```
A4, 3x5 boxes per page, black 7 mm square in each page corner (needed to straighten photos), grey name top-left of each box, covered words underneath. Also writes `doodle-sheets.order.json` (keep it!) and a page-1 PNG preview. Send the PDF to the user.

Tell the user: print at 100 % (no "fit to page"), draw with a fine black felt-tip, one doodle per box, stay inside the box, simple bold lines, leave boxes blank if no idea. Then photograph each page from above in good light with **all 4 corner squares in frame**, and attach the photos in chat (they land in `/root/.claude/uploads/...`).

## 4. Cut + colour

```bash
python3 "$S/cut_doodles.py" --order "My Doodles/doodle-sheets.order.json" --out "My Doodles/doodles" photo1.jpg photo2.jpg ...
python3 "$S/colour_doodles.py" "My Doodles/doodles" --out "My Doodles/doodles-coloured" --colours "#985C45,#D8C7B0,#F3E8DC"
```
- photos of later pages only? add `--first-page N`.
- cut: straightens each photo by its corner squares, cuts every box to a transparent PNG named after the box, skips blanks, warns if a drawing touches the box edge, writes `bank.json` + `contact-sheet.png`. **Look at the contact sheet.** If a page fails ("corner squares not found"), ask for a re-shot photo with all 4 squares visible.
- colour: keeps the black line, fills shapes with brand colours nudged slightly off the line (hand-coloured look). Arrows, ticks, stars, underlines, squiggles stay plain. Options: `--plain name1,name2`, `--assign camera=#985C45`. Ask the user for **their** brand colours (the example ones are hers: rust/sand/cream).

## 5. Put doodles in a video

The user uploads their raw talking video (or gives a path/URL).
```bash
python3 "$S/transcribe.py" --out work --keep-video my-video.mp4
python3 "$S/plan.py" work/my-video.json --bank "My Doodles/doodles-coloured" --fallback "My Doodles/doodles" --out work/plan.json
```
**Show the plan table (time | what I say | doodle) to the user before rendering.** Edit `plan.json` by hand if they want changes. Then:
```bash
python3 "$S/render.py" my-video.mp4 work/plan.json --out out/my-video-doodled.mp4
```
Render writes a still for every doodle + `-check-sheet.jpg`. **Look at the check sheet**; fix warnings (face overlap → lower `--y`, or drop that doodle). Placement rules (from the guide, built in):
- one doodle per spoken idea, ~every 4-6 s (`--every 4.5`), ~2 s each (`--hold 2.0`), one at a time
- centred just under the captions, clear of the face (`--y 0.64` = 64 % down the frame)
- thin cream outline (`--outline "#F3E8DC"`), never enlarged past its drawn size
- don't repeat the same doodle within 12 s (`--no-repeat 12`)

## 6. "Copy me" reel effects (optional)

Her reel's tricks, as a JSON timeline. See `references/effects.md` for every option.
```bash
$SEG "$S/effects.py" find-snaps my-video.mp4   # candidate snap/clap times; confirm by looking at frames
$SEG "$S/effects.py" render spec.json
```
Effects: `bw` (black-and-white on a snap), `background` (person cut out, solid colours swap behind), `strip` (row of past-reel thumbnails scrolls along the bottom and stops), `orbit` (thumbnails circle the head, passing behind it), `scatter` (doodles pop in all around the person, avoiding them), `sticker` (one image, e.g. speech bubble "comment doodle"). Look at stills of the result (ffmpeg `-ss T -frames:v 1`) before sending.

## Notes
- Everything runs in the cloud session; files come back via SendUserFile. Big videos: ask the user to upload the raw file, not a screen recording.
- Person cut-out uses MediaPipe selfie-multiclass; edges are good for one person on a plain-ish background, weaker with motion blur or several people.
- `find-snaps` gives candidates only; it also catches claps, "t/s" sounds and taps.
- Credit: method and placement rules from @take.the.real's doodle-bank guide.
