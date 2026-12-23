# Handoff: start Gate A (scene blocking)

Owner said "go" for Gate A, to be run in a fresh session. Use the `bmad-animotion` skill and read its Gate A route.

## Working rules (owner's)
- Main session orchestrates only; heavy work goes to subagents.
- A fresh zero-context QA reviewer after each fix or stage; never self-grade. Max ~6 images per reviewer.
- Do not edit videos/, topics/, knowledge-gpt/ or scripts/ of the knowledge-base repo. No commit or push to main.
- Keep the final "educational, not medical advice" disclaimer card.
- Approved audio: audio_build/audio/master_mix.wav (197.8 s = 4747 frames at 24 fps). Do not rebuild or change it.
  sha256 starts e69ad2fa7e0c84ab.
- Never edit assets/master/* (LOCKED.sha256).

## State
- Foundry gate 2 passed on a BLOCKING/MINOR split, which is looser than visual-qa.md's fail-closed rule.
  Glutathion was then refixed (fists, shield grip) and passed a fresh review. Stills only; motion unverified.
- "go" was given without answering two questions; defaults in force: keep the blocking/minor bar, keep the fuse anchored to the spike.
- Committed and pushed on khoaowen/test-animation. NOT in git (local to this worktree only): audio_build WAVs incl. master_mix.wav, qa/, raw/, assets/puppets/_r*_backup/.
- Defaults: 1920x1080, living tier, 24 fps, -14 LUFS, voice byo-stems. No working Gemini key.
- Env: put ~/.local/node/node-v24.24.0-darwin-x64/bin first on PATH.
  Python: ~/.local/share/bmad-animotion/2d-tools/.venv/bin/python3. Do not run tools/verify_composite.py (hangs).

## Gate A work
1. Port rig logic from tools/rig_proof.py + assets/puppets/rigs.json (read its notes) to the video code (rigs.js):
   draw order, shield.grip_offset, shield over near arm, arm_near.cuff_line and boot_lift, Goc tuck order,
   2x arm scale, closed claw, FUSE_BOLD / spark.anchor_bold, composite effects from tools/composite.py.
2. Block chapters to the approved audio; run `hyperframes check`; fresh-subagent Gate A QA on rendered frames.

## Must fix in animation
- Second electron's string ends mid-air and vanishes at the snatch: give it a visible anchor and let it snap or stay.

## Open, not blocking
- Polish backlog in qa/qa_report.md (Glutathion shield shape, cape clasps, torso rivets, and earlier items).
- brief.md was reconciled with the masters; script.md was never checked for old character descriptions.
