#!/usr/bin/env python3
"""Generate an image with the Gemini API (stdlib only).

Key is read from $GEMINI_API_KEY or ~/.config/bmad-animotion/gemini.key (never in the repo).
Usage: gemini_image.py "prompt" out.png [--ref ref.png ...] [--model gemini-2.5-flash-image]
"""
import argparse, base64, json, mimetypes, os, sys, urllib.request, urllib.error
from pathlib import Path

def key():
    k = os.environ.get("GEMINI_API_KEY")
    if not k:
        p = Path.home() / ".config/bmad-animotion/gemini.key"
        if p.exists():
            k = p.read_text().strip()
    if not k:
        sys.exit("No key: set GEMINI_API_KEY or write it to ~/.config/bmad-animotion/gemini.key")
    return k

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt"); ap.add_argument("out")
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--model", default="gemini-2.5-flash-image")
    a = ap.parse_args()
    parts = [{"text": a.prompt}]
    for r in a.ref:
        mt = mimetypes.guess_type(r)[0] or "image/png"
        parts.append({"inline_data": {"mime_type": mt, "data": base64.b64encode(Path(r).read_bytes()).decode()}})
    body = json.dumps({"contents": [{"parts": parts}]}).encode()
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{a.model}:generateContent",
        body, {"Content-Type": "application/json", "x-goog-api-key": key()})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=180))
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()[:500]}")
    for c in d.get("candidates", []):
        for p in c.get("content", {}).get("parts", []):
            img = p.get("inlineData") or p.get("inline_data")
            if img:
                Path(a.out).parent.mkdir(parents=True, exist_ok=True)
                Path(a.out).write_bytes(base64.b64decode(img["data"]))
                print("wrote", a.out); return
    sys.exit("No image returned: " + json.dumps(d)[:500])

main()
