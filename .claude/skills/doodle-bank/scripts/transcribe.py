#!/usr/bin/env python3
"""Word-by-word transcripts for reels: URLs, video files, folders of videos, or .txt scripts/captions.

Usage: transcribe.py --out "My Doodles/transcripts" https://www.instagram.com/reel/XXXX/ reel2.mp4 scripts/
Writes one <name>.json per reel: {"source": ..., "words": [{"word", "start", "end"}], "text": ...}.
Text files have words without times (fine for counting, not for placing doodles).
"""
import argparse, json, os, re, subprocess, sys, tempfile
from pathlib import Path

WX = Path.home() / ".cache/watch/whisperx-venv/bin/whisperx"
VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".mp3", ".m4a", ".wav"}


def slug(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", s).strip("-")[:60] or "reel"


def download(url, folder):
    out = subprocess.run(["yt-dlp", "-q", "--no-warnings", "-f", "b[ext=mp4]/b", "-o", str(folder / "%(id)s.%(ext)s"),
                          "--print", "after_move:filepath", url], capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(out.stderr.strip().splitlines()[-1] if out.stderr.strip() else "download failed")
    return Path(out.stdout.strip().splitlines()[-1])


def whisper_words(media, language=None):
    if not WX.exists():
        raise RuntimeError("WhisperX missing: run setup.sh (needs the watch skill)")
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(media), "-ac", "1", "-ar", "16000", str(wav)], check=True)
        cmd = [str(WX), str(wav), "--model", os.environ.get("DOODLE_WHISPER_MODEL", "small"), "--device", "cpu",
               "--compute_type", "int8", "--output_dir", tmp, "--output_format", "json", "--vad_method", "pyannote"]
        if language:
            cmd += ["--language", language]
        env = dict(os.environ, PYANNOTE_METRICS_ENABLED="0", PYTHONWARNINGS="ignore")
        r = subprocess.run(cmd, capture_output=True, text=True, env=env)
        js = Path(tmp) / "a.json"
        if not js.exists():  # alignment model unavailable: fall back to segment timing
            r = subprocess.run(cmd + ["--no_align"], capture_output=True, text=True, env=env)
        if not js.exists():
            raise RuntimeError("WhisperX failed: " + (r.stderr.strip().splitlines() or ["?"])[-1])
        data = json.loads(js.read_text())
    words = []
    for seg in data.get("segments", []):
        ws = [w for w in seg.get("words", []) if "start" in w]
        if ws:
            words += [{"word": w["word"].strip(), "start": round(w["start"], 2), "end": round(w["end"], 2)} for w in ws]
        else:  # spread the segment's words evenly over its time
            toks = seg.get("text", "").split()
            span = (seg["end"] - seg["start"]) / max(len(toks), 1)
            words += [{"word": t, "start": round(seg["start"] + i * span, 2), "end": round(seg["start"] + (i + 1) * span, 2)}
                      for i, t in enumerate(toks)]
    return words


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sources", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--language", default=None, help="two-letter spoken language, e.g. en, fr")
    ap.add_argument("--keep-video", action="store_true", help="keep downloaded videos in <out>/videos")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    items = []
    for s in a.sources:
        p = Path(s)
        if p.is_dir():
            items += sorted(x for x in p.iterdir() if x.suffix.lower() in VIDEO | {".txt", ".md"})
        else:
            items.append(s)
    dl_dir = out / "videos" if a.keep_video else Path(tempfile.mkdtemp(prefix="doodle-dl-"))
    dl_dir.mkdir(parents=True, exist_ok=True)
    ok, failed = 0, []
    for it in items:
        try:
            if isinstance(it, Path) and it.suffix.lower() in {".txt", ".md"}:
                text = it.read_text(errors="ignore")
                rec = {"source": str(it), "words": [{"word": w} for w in text.split()], "text": text}
                name = it.stem
            else:
                media = download(it, dl_dir) if str(it).startswith("http") else Path(it)
                words = whisper_words(media, a.language)
                rec = {"source": str(it), "video": str(media), "words": words, "text": " ".join(w["word"] for w in words)}
                name = media.stem
            (out / f"{slug(name)}.json").write_text(json.dumps(rec, indent=1))
            ok += 1
            print(f"ok   {name}: {len(rec['words'])} words")
        except Exception as e:  # keep going; report at the end
            failed.append(f"{it}: {e}")
            print(f"FAIL {it}: {e}", file=sys.stderr)
    print(f"{ok} transcript(s) -> {out}")
    if failed:
        print("could not read:\n  " + "\n  ".join(failed))


if __name__ == "__main__":
    main()
