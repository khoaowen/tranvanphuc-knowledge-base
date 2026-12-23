#!/usr/bin/env python3
"""Synthesize Vietnamese narration stems from ../script.md with Piper (vi_VN-vais1000-medium).

Parses cue lines like:  - `00_narrator` [warm]: text <!-- comment -->
Strips HTML comments and the bracketed delivery tag, synthesizes each cue with the Piper CLI,
and writes audio/stems/<stem_id>.wav (48 kHz mono PCM16, resampled with ffmpeg).

Stem naming follows bmad-animotion build_audio.py: one file per stem id (`audio/stems/{id}.wav`).
Cues that share a stem id (e.g. every `00_narrator` line) are concatenated in script order,
separated by --gap seconds of silence, into that single file.

Usage (stdlib only; Piper itself runs from its own venv):
  python3 tools/piper_stems.py                      # whole script -> audio/stems/
  python3 tools/piper_stems.py --chapter 1 --out /tmp/stems_test
  python3 tools/piper_stems.py --force              # overwrite existing stems
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

PIPER_ROOT = pathlib.Path.home() / ".local/share/bmad-animotion/vi-tts/piper"
DEFAULT_MODEL = PIPER_ROOT / "voices/vi_VN-vais1000-medium.onnx"
DEFAULT_PYTHON = PIPER_ROOT / ".venv/bin/python"
SR_OUT = 48000

CUE_RE = re.compile(r"^- `(\d+_[a-zA-Z0-9_]+)`(?:\s*\[([^\]]*)\])?:\s*(.+)$", re.M)
CHAPTER_RE = re.compile(r"^## Chapter (\d+):", re.M)
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def parse_cues(script_md: pathlib.Path, chapter: int | None) -> list[tuple[str, str]]:
    """Return [(stem_id, text)] in script order, optionally limited to one chapter."""
    raw = COMMENT_RE.sub("", script_md.read_text(encoding="utf-8"))
    parts = CHAPTER_RE.split(raw)  # [preamble, num, body, num, body, ...]
    cues: list[tuple[str, str]] = []
    for i in range(1, len(parts), 2):
        if chapter is not None and int(parts[i]) != chapter:
            continue
        for m in CUE_RE.finditer(parts[i + 1]):
            text = re.sub(r"\s+", " ", m.group(3).replace("_", "").replace("`", "")).strip()
            if text:
                cues.append((m.group(1), text))
    if not cues:
        raise SystemExit(f"No cues found in {script_md}" + (f" for chapter {chapter}" if chapter else ""))
    return cues


def synth_wav(python: pathlib.Path, model: pathlib.Path, text: str, out_wav: pathlib.Path, length_scale: float) -> None:
    subprocess.run(
        [str(python), "-m", "piper", "-m", str(model), "-f", str(out_wav), "--length-scale", str(length_scale)],
        input=text, text=True, check=True,
    )


def build_stem(python: pathlib.Path, model: pathlib.Path, texts: list[str], out_wav: pathlib.Path, gap: float, length_scale: float) -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        inputs: list[pathlib.Path] = []
        for n, text in enumerate(texts):
            raw = tmp / f"cue_{n:03d}.wav"
            synth_wav(python, model, text, raw, length_scale)
            inputs.append(raw)
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for p in inputs:
            cmd += ["-i", str(p)]
        # Resample every cue to 48 kHz mono, pad all but the last with `gap` seconds of silence, then concat.
        chains = []
        for n in range(len(inputs)):
            pad = f",apad=pad_dur={gap}" if n < len(inputs) - 1 else ""
            chains.append(f"[{n}:a]aresample={SR_OUT},aformat=sample_fmts=s16:channel_layouts=mono{pad}[a{n}]")
        labels = "".join(f"[a{n}]" for n in range(len(inputs)))
        filt = ";".join(chains) + f";{labels}concat=n={len(inputs)}:v=0:a=1[out]"
        cmd += ["-filter_complex", filt, "-map", "[out]", "-ar", str(SR_OUT), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)]
        subprocess.run(cmd, check=True)


def main() -> int:
    project = pathlib.Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--script", type=pathlib.Path, default=project / "script.md")
    ap.add_argument("--out", type=pathlib.Path, default=project / "audio/stems", help="output directory")
    ap.add_argument("--chapter", type=int, help="only cues of this chapter number")
    ap.add_argument("--model", type=pathlib.Path, default=DEFAULT_MODEL)
    ap.add_argument("--python", type=pathlib.Path, default=DEFAULT_PYTHON, help="python of the Piper venv")
    ap.add_argument("--gap", type=float, default=0.35, help="silence between cues sharing a stem id (s)")
    ap.add_argument("--length-scale", type=float, default=1.0, help="Piper speaking rate (>1 slower)")
    ap.add_argument("--force", action="store_true", help="overwrite existing stem WAVs")
    args = ap.parse_args()

    for path in (args.model, args.python):
        if not path.exists():
            raise SystemExit(f"Missing {path}")
    cues = parse_cues(args.script, args.chapter)
    stems: dict[str, list[str]] = {}
    for stem_id, text in cues:
        stems.setdefault(stem_id, []).append(text)

    args.out.mkdir(parents=True, exist_ok=True)
    for stem_id, texts in stems.items():
        out_wav = args.out / f"{stem_id}.wav"
        if out_wav.exists() and not args.force:
            print(f"[skip] {out_wav} exists (use --force)")
            continue
        build_stem(args.python, args.model, texts, out_wav, args.gap, args.length_scale)
        print(f"[ok] {out_wav} ({len(texts)} cue(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
