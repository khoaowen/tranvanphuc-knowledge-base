#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "soundfile>=0.12", "faster-whisper>=1.0"]
# ///
"""Run bmad-animotion build_audio.py with Vietnamese alignment: patches faster-whisper to the multilingual
`small` model and language=vi (the stock script hardcodes base.en). Usage:
  uv run tools/build_audio_vi.py --project audio_build --stage align,mix"""
import importlib.util, pathlib, sys
import faster_whisper
_orig = faster_whisper.WhisperModel
class VI(_orig):
    def __init__(self, name, *a, **k): super().__init__("small", *a, **k)
    def transcribe(self, audio, **kw): kw["language"] = "vi"; return super().transcribe(audio, **kw)
faster_whisper.WhisperModel = VI
src = pathlib.Path.home() / ".agents/skills/bmad-animotion/scripts/build_audio.py"
sys.path.insert(0, str(src.parent))
spec = importlib.util.spec_from_file_location("build_audio", src); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sys.exit(m.main() or 0)
