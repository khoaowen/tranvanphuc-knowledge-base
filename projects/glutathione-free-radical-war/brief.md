---
title: "Cuộc chiến gốc tự do và glutathion"
slug: glutathione-free-radical-war
craft_tier: living
atmosphere_tier: living
fps: 24
resolution: 1920x1080
target_lufs: -14.0
language: vi
runtime_target: 3:30 (range 3:00–4:00)
---

# Cuộc chiến gốc tự do và glutathion

## Source & Fidelity

- Source: `videos/2026-10-10-so-135-glutathione-…/summary.md` (Số 135, V-Qfwjo28Zg). Read-only; never edited by this project.
- Scope = only what the summary states, mainly 00:04:04–01:08:08. Every script beat cites a source timestamp.
- Out of scope: skin-whitening claims, supplement dosing or products, viewer testimonials, any personal advice.
- Gap: the summary gives glutathione's role ("mobile troops", "king of antioxidants", depletion → chronic disease/ageing) but not its molecular mechanism. The film does not invent one.
- Must end with the disclaimer card (see below).

## Audience & Goal

Vietnamese-speaking general public. After 3.5 min the viewer can say: free radicals are electron-hungry molecules that start a chain of damage; the body has a three-step defence; glutathione is the roaming defender in that defence.

## Story & Visual Style Bible

- **Medium:** backlit paper-cutout theatre. Layered cardstock with visible fibre, torn edges and brad-pin joints. A shallow stage box (5–6 depth planes) with a warm lamp behind translucent paper.
- **Palette:** cream and kraft paper base; amber lamp glow. Cell world = pink, peach and cream with a warm amber glow around the nucleus (mint-teal only appears as a faint edge glow in the restored mood). Free radicals = dark purple with crimson layers, yellow eyes, and a gold spark on the lit-fuse electron; the attack mood adds red-orange sparks and purple shadow driven by lighting. Glutathione = teal armour with gold trim and a gold-lined cape.
- **Lighting bible:** key lamp from back-left, warm 2800K. Cool teal rim from front-right. Soft paper drop-shadow between planes, down and right. Free-radical scenes dim the lamp slightly and flicker. Glutathione scenes brighten it.
- **Camera feel:** locked proscenium with slow parallax drift. Occasional push-in to the cell membrane.
- **Craft & Atmosphere Tier:** `living`. Expanded expressions, quiet ambient layers (drifting paper dust, flickering lamp), secondary follow-through on capes and scarves.

## Recurring Cast

| Role | Look | Rig notes |
|---|---|---|
| **Tế Bào** (hero cell) | Round pink watercolour-style paper cell with a glowing gold nucleus on the belly, glossy highlight, blush cheeks, small stub arms and legs; no scarf | Two body poses; swappable face discs on one body: soft smile, wincing with sweat drop (hurt), relieved/happy open-mouth; separate arm and leg pieces |
| **Gốc Tự Do** (free radical) | Dark purple spiked star with layered crimson spikes behind, yellow eyes, sly toothy grin, claw hands; a dangling lit-fuse string with a gold spark is the lone electron | Several poses and expressions (sneer, scheming, gleeful with lightning sparks, dizzy defeated with spent fuse); loose spikes, arms, eyes and mouth as separate pieces; snatch gesture |
| **Glutathion** | Roaming guardian in teal armour and helmet with gold trim, gold boots and cuffs, gold-lined cape, winged shield badge on the chest, round teal shield with a gold sun emblem | Detached-head rig: stern, wincing, happy open-mouth; standing, walking and shield-brace poses; cape, shield, arms and legs as separate pieces |
| Chorus (cảm tử / đặc nhiệm) | Six flat teal blob figures of one design (round body, two dot eyes, no mouth, dark navy outline), varied poses (standing, arms up, walking, arms out, waving, one holding a small shield). No distinct per-role figures; the sacrifice squad (vitamin C, albumin, uric acid) and special-ops squad (catalase = stationary tough guard) are told by script and action, not by costume | Instanced cutouts, simple |
| **Narrator** | Voice only | No on-screen body |

## Recurring Sets

1. **Inside the cell:** layered pink and peach paper stage with a raised floor, organelle cutouts (mitochondria, Golgi-like folds) and a glowing gold nucleus at the centre; no power plant or chimney. Moods: calm (warm amber), attack (dim, purple and crimson shadow, red-orange sparks and paper shards from the right), restored (amber glow with faint mint edge light).
2. **Membrane wall:** a brick wall of lipid bricks. This is the set for the domino collapse.
3. **Outside world / autumn:** a short opening set with falling leaves.
4. **Closing card:** plain paper stage with the disclaimer.

## Open decisions

- **Vietnamese TTS lane:** the starter `audio_config.json` voice (`af_heart`) is English. Pick a Vietnamese-capable provider or record the voice yourself before audio QA.
- **Image lane for character sheets:** host-agent, local ComfyUI, local CLI, or BYO photos or drawings.
- **Recorded voice:** do you plan to swap in your own voice, or the doctor's? (Using his voice needs his permission.)

## Disclaimer card (required, final 8 s)

> "Nội dung mang tính giáo dục, tóm tắt từ video của bác sĩ Trần Văn Phúc, không phải lời khuyên y khoa cá nhân và không thay thế việc khám, chẩn đoán hay điều trị của nhân viên y tế. Nếu có vấn đề sức khỏe, hãy hỏi bác sĩ."

## Look-dev lock (approved)
Master references in `assets/master/` (hashes in LOCKED.sha256): te_bao, goc_tu_do, glutathion, chorus sheets; stage_calm / stage_attack / stage_restored mood frames. Face discs swap on one body for Te Bao expressions. Attack red glow driven by lighting, not baked.

## Reconciled with locked masters
Character, palette and set descriptions above were updated to match `assets/master/*.jpeg`, which win over any earlier text. Story, structure and the disclaimer card are unchanged.
