# effects.py spec reference

Run: `~/.cache/doodle-bank/seg-venv/bin/python scripts/effects.py render spec.json`
Paths in the spec (`input`, `output`, `images`) are relative to the spec file's folder. Times are seconds in the source video. `images` take globs. Audio is copied from the input.

```json
{
  "input": "reel.mp4", "output": "reel-fx.mp4", "seed": 7,
  "effects": [ ... ]
}
```

| type | keys (default) | what it does |
|---|---|---|
| `bw` | `start`, `end` | whole frame black-and-white (her finger-snap trick: snap → grey, snap → colour) |
| `background` | `start`, `end`, `colours: [[t, "#hex"], ...]` | person cut out (MediaPipe), solid colour behind; each colour holds from its time until the next |
| `strip` | `start`, `end`, `images`, `y` (0.72), `speed` (0.22 screen-widths/s), `stop` (=end) | row of white-bordered rounded thumbnails slides in along the bottom, freezes at `stop` |
| `orbit` | `start`, `end`, `images`, `turns` (1.0) | thumbnails circle the head; cards on the far side pass **behind** the person |
| `scatter` | `start`, `end`, `images`, `count` (40), `stagger` (auto, ≤0.08 s) | doodles pop in one after another all around the person, never on them |
| `sticker` | `start`, `end`, `image`, `x` (0.5), `y` (0.5), `width` (0.3) | one image (speech bubble, logo, PDF mockup) pops in at x,y (shares of the frame) |

Her reel, for reference (63 s): snap → B&W 19.5-21.0 s; pink/blue/purple/terracotta background 24-27.2 s; strip of her past reels 31-37 s then they rise and orbit her head 38-42 s; doodle scatter 46-51.5 s; "comment doodle" bubble + PDF mockup + outro card at the end. Word-by-word captions and per-word doodles run the whole time (captions: do in Edits/CapCut, or the video-editor skill).

Thumbnails of past reels: `ffmpeg -ss 1 -i reel.mp4 -frames:v 1 thumbs/r1.jpg` per reel (transcribe.py `--keep-video` keeps the downloads).

Snap times: `effects.py find-snaps video.mp4` lists candidates (bright sudden sounds). Check the frames at those times for the hand before using them.

Speed: ~2.5 s of processing per second of 1080x1920 video on CPU. Render a short `ffmpeg -ss A -to B` clip first to test.
