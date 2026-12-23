#!/usr/bin/env python3
"""Build audio_build/: a derived sub-project with one stem per cue, so bmad-animotion build_audio.py
can align each cue. script.md repeats `00_narrator`; the engine wants unique ids (NN_narrator).
Reads ../script.md (never edits it). Writes audio_build/{script.md,audio_config.json,audio/stems/NN_narrator.wav}.
Voice: Piper (see piper_stems.py). Usage: python3 tools/make_cue_build.py [--force]"""
import argparse, json, pathlib, re, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import piper_stems as ps
P = pathlib.Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(); ap.add_argument("--force", action="store_true"); ap.add_argument("--length-scale", type=float, default=1.0)
a = ap.parse_args()
raw = ps.COMMENT_RE.sub("", (P / "script.md").read_text(encoding="utf-8"))
parts = ps.CHAPTER_RE.split(raw)
titles = dict(re.findall(r"^## Chapter (\d+):\s*(.+?)\s*$", (P / "script.md").read_text(encoding="utf-8"), flags=re.M))
out = P / "audio_build"; (out / "audio/stems").mkdir(parents=True, exist_ok=True)
lines, n = [], 0
for i in range(1, len(parts), 2):
    ch = parts[i]; lines.append(f"\n## Chapter {ch}: {titles[ch]}\n")
    for m in ps.CUE_RE.finditer(parts[i + 1]):
        text = re.sub(r"\s+", " ", m.group(3).replace("`", "")).strip()
        n += 1; sid = f"{n:02d}_narrator"
        lines.append(f"- `{sid}` [{(m.group(2) or '').strip()}]: {text}")
        wav = out / "audio/stems" / f"{sid}.wav"
        if wav.exists() and not a.force: continue
        with tempfile.TemporaryDirectory() as td:
            raw_wav = pathlib.Path(td) / "c.wav"
            ps.synth_wav(ps.DEFAULT_PYTHON, ps.DEFAULT_MODEL, text.replace("_", ""), raw_wav, a.length_scale)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw_wav), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=True)
        print("[ok]", wav.name)
(out / "script.md").write_text("---\ntitle: \"Cuộc chiến gốc tự do và glutathion\"\nfps: 24\n---\n" + "\n".join(lines) + "\n", encoding="utf-8")
import unicodedata
def ascii_slug(t):
    t = t.replace("đ", "d").replace("Đ", "D"); t = unicodedata.normalize("NFD", t)
    return re.sub(r"[^a-z0-9]+", "_", "".join(c for c in t if unicodedata.category(c) != "Mn").lower()).strip("_")[:28]
cfg = json.loads((P / "audio_config.json").read_text(encoding="utf-8"))
cfg["chapters"] = {k: {"id": f"ch{int(k):02d}_{ascii_slug(v)}", "title": v} for k, v in titles.items()}
(out / "audio_config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2))
print(json.dumps(cfg["chapters"], ensure_ascii=False))
print(n, "cues")
