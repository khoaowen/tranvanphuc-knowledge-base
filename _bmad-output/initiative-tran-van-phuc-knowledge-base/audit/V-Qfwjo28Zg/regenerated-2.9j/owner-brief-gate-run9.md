# Owner decision brief — story 2.9, V-Qfwjo28Zg, candidate 2.9j, gate run 9

Status: V-Qfwjo28Zg stays **blocked**. No gate was run for this brief. Nothing here is a decision: `omissions-decided.json`, `summary.md`, `videos/`, `transcript.md` and `raw/` are untouched. Only the owner fills `disposition`, `source`, `rationale` and `date`.

Evidence: `gate-run9/record.md` and `gate-run9/review.md` (`owner_gate.model_coverage.omissions`, `owner_gate.gaps.pending`), transcript SHA `dedb6e4d…76e4`, summary SHA `12ae7919…48d7`. Verdict is `provisional fail`: 590 claims, 579 pass, 11 owner_asserted, 0 fail, 0 concerns, 4 model omissions, 61 pending caption gaps. Inbox ids for this brief: D-030..D-033.

Timestamps below are transcript captions (`transcript.md`). `*` marks the caption(s) the gate reports.

## How to record a decision

- Model omissions (Part A): run `python3 scripts/draft_omissions.py --model-omissions <video-dir>`. It prints blank `kind: model-omission` entries and writes no file. It reads `review.md`, which lives only in this audit dir, so the helper needs a scratch copy of the video dir with `review.md` added. I did not run it here, because copying outside the worktree was not permitted in this session. Each of the four quotes occurs exactly once in the transcript, so none is `ambiguous-location`.
- Caption gaps (Part B): entries without `kind`. `python3 scripts/draft_omissions.py <video-dir>` refuses to run while `omissions-decided.json` exists. Use `--reviewed` to print blank drafts for gap captions, or hand-write entries with the caption IDs and hashes in the `pending` list of `review.md`. A range may be at most 300 s.
- Dispositions: omissions take `accepted-omitted` or `to-add`. Gaps take `accepted-omitted`, `reviewed`, `to-add`, `summarised-by` or `covered`. `reviewed` is bound to the current `summary.md` and stops applying after any summary edit. `accepted-omitted` is bound to the captions only. `to-add` means the summary must change, and that goes in a separate change, because `./review-summaries` never edits `summary.md`.
- Any new entry changes `omissions-decided.json`, so it needs a new gate run, with its own owner yes. None is authorised now.
- Policy: summaries and docs carry no medical advice. A `to-add` on a testimonial must be worded as what the person reported, not as a claim or a recommendation.

Background: the 63 existing decisions are `accepted-omitted` entries from the owner's blanket rule of 2026-12-15, based on run 8's audit (0 omissions). Run 9 found 4 omissions, and its claim evidence maps differently, so 61 gaps fall outside every decided range. The record notes that an accepted gap is not a pass.

---

## Part A — model omissions (4)

Choices for each: **(A) accepted-omitted** (leave it out, say why), **(B) to-add** (the summary must include it; blocks until a summary change covers it), or **(C) defer** (no entry; stays blocking).

### A1. 01:20:23–01:20:32 — viewer testimonial: allergic dermatitis and eye discharge cleared

Gate topic: a 50-year-old viewer reports that allergic dermatitis and eye discharge (ghèn mắt) cleared after micronutrient supplementation.

Transcript context (a viewer letter the host is reading out):

```
[01:20:10] trong phòng kín, sợ ánh sáng, sợ âm
[01:20:12] thanh. Tiếng ồn kéo dài từ hai đến ba
[01:20:15] ngày. Mỗi lần đau tôi chỉ biết uống
[01:20:17] thuốc giảm đau dù biết là không tốt. Đau
[01:20:20] đến mức chỉ mong nhanh chóng đến tuổi
* [01:20:23] mãn kinh cho đỡ đớn đau. Kỳ lạ thay, sau
* [01:20:27] năm tháng bổ sung vi chất, giờ tôi đã
* [01:20:29] hết đau đầu, hết viêm da dị ứng và hết
* [01:20:32] cả ghen mắt lèm nghèm mỗi sáng. Giờ tôi
[01:20:35] chỉ mong khỏi nốt bệnh viêm xoang và hen
[01:20:38] phế quản nữa là không còn gì hạnh phúc
```

Considerations: it is one viewer's self-report inside a letter, with no claim by the doctor. The summary does not mention the dermatitis or the eye discharge (grep of `summary.md`). Adding it means a health outcome in a published page, which falls under the medical-advice rule.

### A2. 01:38:03–01:38:35 — the doctor's own childhood malnutrition and recovery

Gate topic: the doctor says they lacked many nutrients in childhood, which led to malnutrition and illness, and that they struggled to recover their intellect.

Transcript context (answer to a student, section `[01:36:23]` in the summary):

```
[01:37:49] tuổi ấu thơ với cái điều kiện thiếu ăn
[01:37:52] thiếu mặc rất khó khăn, tôi bị suy dinh
[01:37:54] dưỡng, tôi cũng từ cõi chết trở về nhưng
[01:37:57] mà vượt qua chính bản thân mình đấy là
[01:37:58] cái điều khó khăn nhất để tôi có thể
[01:38:00] thành công được đến ngày hôm nay.
* [01:38:03] Thế và có thể nói rằng những năm tháng
* [01:38:04] tuổi Âu thơ của tôi là vì thiếu các cái
* [01:38:07] vi chất, thếu cả khối dinh dưỡng, thiếu
* [01:38:09] cả khối vitamin, thiếu cả khối về khoáng
* [01:38:12] chất cũng như là các cái thành phần khác
* [01:38:14] nữa có chăng đầy đủ trong thời kỳ đó có
* [01:38:16] lẽ rằng là nước và chất xơ. Thế còn
* [01:38:19] ngoài nước và chất xơ thì để có protein,
* [01:38:21] có đạm, có chất béo, có tinh bột, có
* [01:38:25] vitamin, có khoáng chất thì chắc chắn
* [01:38:26] rằng là tôi thiếu rất nhiều. cho nên mới
* [01:38:29] suy dinh dưỡng với bệnh tật như vậy. Và
* [01:38:31] tôi cũng đã phải vật lộn với lại những
* [01:38:33] các cái năm tháng đó để giành giật lại
* [01:38:35] được lấy cái trí tuệ cho bản thân mình
[01:38:37] và đi được tới cái chặng đường ngày hôm
```

Considerations: the summary (line 235) keeps the surrounding advice, and the passage just before it (01:37:49–01:38:00) is the doctor's own malnutrition and "back from the dead" remark. The omitted part spells out which nutrients were lacking. 32 s, so one entry covers it.

### A3. 02:08:05–02:08:13 — viewer cut carotene entirely, jaundice still did not clear

Gate topic: the viewer cut carotene from their diet entirely and the jaundice still did not resolve.

Transcript context (doctor discussing the case in summary section `[02:06:24]`):

```
[02:07:51] hiểu các tài liệu thì chị thấy rằng đây
[02:07:53] chị đang rơi vào trường hợp là thiếu máu
[02:07:55] thiếu sắt,
[02:07:56] >> thiếu máu nhược sắc do thiếu sắt và nó
[02:08:00] gây ra một cái hiện tượng là tan hồng
[02:08:02] cầu. tan hồng cầu gây ra vàng da. Thế
* [02:08:05] rồi thì chị đặt cái câu hỏi là có phải
* [02:08:08] do ăn caroten mà dẫn tới là nó vàng da
* [02:08:11] các thứ như thế không? Chị cắt hoàn toàn
* [02:08:13] chế độ caroten vẫn không đủ. Thế nhưng
[02:08:15] sau khi chị bổ sung vi chất thì thế nào
[02:08:18] ạ? Thay đổi hoàn toàn.
```

Considerations: the summary discusses carotene in section `[02:12:08]` and line 787 ("đừng tránh betacaroten"), so this fact is the case-history premise for that discussion. It is a report about one viewer, so a `to-add` should stay attributed ("the viewer asked whether carotene caused it and cut it out; the jaundice stayed").

### A4. 04:12:21–04:12:29 — COPD air trapping linked to bronchiectasis and alveolar distension

Gate topic: the doctor links air trapping in COPD to giãn phế quản and giãn phế nang.

Transcript context (advice to the patient, section `[04:11:00]`):

```
[04:12:14] bác làm được theo tôi hướng dẫn, tôi tin
[04:12:16] rằng chỉ độ cỡ độ 6 tháng, 1 năm sau bác
[04:12:19] sẽ thay đổi thành một cái con người rất
* [04:12:21] khác. Và trong bệnh phổi tắc nghẽn mãn
* [04:12:24] tính thì cái bẫy khí cái tre tức là bẫy
* [04:12:26] khí từ giãn phế quản từ giãn phế nang
* [04:12:29] đấy là một cái câu chuyện rất phức tạp
[04:12:31] mà chúng ta không có cách nào khác đó là
[04:12:33] phải bổ sung vi chất thật tốt cộng với
```

Considerations: "giãn phế nang" already appears in the summary (lines 468–471, 531), but only about the CT findings. The doctor says the mechanism is "very complicated" and gives no detail. A `to-add` here would need care so that the summary does not state a clinical mechanism the doctor does not explain.

For each of A1–A4, the owner sets: [ ] A accepted-omitted  [ ] B to-add  [ ] C defer. Rationale and date to be written by the owner.

---

## Part B — 61 pending caption gaps, in 10 groups

Choices for each group: **(1) accepted-omitted**, **(2) reviewed** (the owner reads the captions against this `summary.md` and accepts its treatment; void after any summary edit), **(3) to-add**, **(4) summarised-by / covered** (only when a summary line really covers it), **(5) defer**. The owner may take a different choice per group. Group windows follow `record.md`; the exact ranges are in `review.md` under `owner_gate.gaps.pending`.

### B1. 00:15:07–00:15:08 (1 gap) — smoking as a free-radical source

Summary section `[00:15:00]` covers cigarettes and alcohol.

```
[00:15:03] hạn như là thuốc lá chúng ta sử dụng.
[00:15:05] Đây chính là cái thành phần mà gây ra
* [00:15:07] gốc tự do rất nhiều. Thuốc lá gây ra gốc
[00:15:10] tự do rất nhiều. Đến nỗi mà người ta
```

Gap text: "gốc tự do rất nhiều. Thuốc lá gây ra gốc" — a repetition of the point the section already makes.

### B2. 00:38:04–00:40:17 (41 gaps, about 133 s) — the "family" analogy for H₂O₂ and the hydroxyl radical

Spans the end of summary section `[00:33:42]` (H₂O₂) and the start of `[00:39:29]` (hydroxyl, OH·). One `accepted-omitted` or `reviewed` entry fits (under 300 s). The gate reports 41 captions here, including two at 00:38:44.

Content, from the transcript:
- 00:38:04–00:38:28: a family with balanced charge looks calm outside but "the two spouses are scheming inside". H₂O₂ is why hydrogen peroxide is put on wounds, destroys tissue, virus and bacteria, and foams.
- 00:38:44–00:38:47: "sủi bọt … đấy chính là cái lý do của H2O2 này" (foaming is the reason for H₂O₂).
- 00:38:49–00:39:22: the first family tricks the second into taking its stray child; the second family robs H⁺ and becomes H₂O₂, "oxy già".
- 00:39:24–00:39:42: host: "Is this free radical easy?" Doctor: "Very easy." The third radical, hydroxyl, is the OH group, written with a dot for the lone electron.
- 00:39:52–00:40:17: how hydroxyl forms from the H₂O₂ family, which "hides something dangerous inside".

First and last gap captions:

```
* [00:38:04] >> Thế thì cái gia đình này bây giờ cái
* [00:38:06] phòng của nó thì nghe có vẻ là yên ổn
...
* [00:40:14] bên trong rất khủng. Che đậy ở bên trong
* [00:40:16] rất khủng. Thì cái H2O2 này nó là một
[00:40:19] gia đình không bền vững. Không bền vững
```

The full caption text is in `transcript.md` lines for 00:38:04–00:40:17.

Considerations: mostly analogy and repetition. The hydroxyl definition at 00:39:26–00:39:42 is the only passage that adds a fact (OH group, dot notation); check that `[00:39:29]` already says so before accepting. The rest is 00:38:44 "sủi bọt" (wound foaming), which is the explanation of oxy già use on wounds. If you accept only part, the entry's `range` and `evidence.segments` must hold exactly the same captions, and a split needs two entries.

### B3. 01:06:39–01:06:40 (1 gap) — glutathione for skin whitening

Summary section `[01:06:19]`.

```
[01:06:36] nhất là các chị em phụ nữ muốn da trắng
[01:06:38] da
* [01:06:39] >> thì các chị em mua về để bổ sung cái sản
[01:06:41] phẩm này. Vậy thực sự nó là gì? Nó như
```

Gap text: a host interjection finishing a sentence ("…so women buy it to supplement").

### B4. 01:21:42–01:21:43 (1 gap) — start of a viewer letter

Summary section `[01:21:37]`.

```
[01:21:37] Em xin phép được gửi vài dòng chia sẻ
[01:21:39] tới bác sĩ và chương trình.
* [01:21:42] Tình trạng của em trước đây. Từ năm 2017
[01:21:45] đến nay, da của em đặc biệt là lòng bàn
```

Gap text: "Tình trạng của em trước đây. Từ năm 2017" — the onset year (2017) of the viewer's skin condition. Check whether the summary gives the year.

### B5. 01:37:20–01:37:21 (1 gap) — doctor to a student

Summary section `[01:36:23]` (line 235 states "con người sinh ra không phải…").

```
[01:37:16] một trong những cái chìa khóa để sau này
[01:37:18] các bạn thành công. Và thưa với bạn anh
* [01:37:20] Anh, con người ta sinh ra không phải ông
[01:37:24] trời cũng cho tất cả mọi người có được
```

Gap text: "Anh, con người ta sinh ra không phải ông" — the opening of a sentence the summary already renders.

### B6. 01:47:16–01:47:21 (3 gaps) — autumn imagery

Summary section `[01:47:01]` ("Glutathion và gốc tự do, nhìn qua thơ văn và hội họa").

```
[01:47:11] tự do. Và khi nhắc đến cái thì chúng ta
[01:47:14] sẽ phải hình dung rằng buổi ngày hôm nay
* [01:47:16] chúng ta đang nói về mùa thu tháng 10,
* [01:47:18] nói về mùng 10 tháng 10 chúng ta sẽ thấy
* [01:47:20] mùa của thu hoạch hoa trái, chúng ta sẽ
[01:47:23] thấy mùa lá dụng, chúng ta sẽ phải liên
```

Gap text: October autumn as the season of harvest, leading to falling leaves and then free radicals. Scene-setting.

### B7. 02:55:39–02:55:40 (1 gap) — patient profile

Summary section `[02:53:59]`.

```
[02:55:32] là Lương Trắc Nghiên, giới tính nam,
[02:55:35] sinh năm 1953, có nghĩa là năm nay 73
* [02:55:39] tuổi. Chỉ số cơ thể, chiều cao cân nặng
[02:55:43] cao 1,50, nặng 42 kg. Số đo ba vòng,
```

Gap text: "tuổi. Chỉ số cơ thể, chiều cao cân nặng" — the age ends and body measurements begin. The measurements themselves sit in neighbouring captions that the gate counts as covered. This is a sentence break between the age and the measurements, with no new fact in the gap.

### B8. 03:10:49–03:10:54 (3 gaps) — loss of muscle mass

Summary section `[03:09:46]`.

```
[03:10:42] cây cổ thụ bọc chặt lấy khung xương.
[03:10:46] Lớp mỡ trung tâm và khối mỡ nội tạng bị
* [03:10:49] bào nhẵn, nhưng cay đắng [âm nhạc] nhất
* [03:10:51] chính là sự tiêu biến nghiêm trọng của
* [03:10:53] khối cơ bắp.
[03:10:57] Sự teo cơ tàn nhẫn này chính là hệ quả
```

Gap text: "the most bitter thing is the severe loss of muscle mass". It is a fact (severe muscle loss), written in dramatic language. Check that the summary says it near `[03:09:46]`; if not, this is a candidate for `to-add`.

### B9. 04:08:26–04:08:31 (3 gaps) — lesson from the patient's case

Summary section `[04:04:39]` (family support for elderly people).

```
[04:08:22] sống cho chính bản thân mình. Trân nhà
[04:08:24] bác Nghiên cũng thế, đây là một cái bài
* [04:08:26] học để cho rất nhiều những bác đang có
* [04:08:28] những cái hoàn cảnh khi bắt đầu bước
* [04:08:30] sang cái tuổi xế chiều, chúng ta khó
[04:08:31] khăn về mặt kiến thức thì chúng ta cần
[04:08:33] phải có con cháu hỗ trợ. Tuy nhiên chúng
```

Gap text: the case is a lesson for many elderly people in the same situation, who find knowledge hard and need help from their children and grandchildren. Check against section `[04:04:39]`'s wording.

### B10. 04:44:59–04:45:12 (6 gaps) — glutathione needs cofactors

Summary section `[04:44:28]` (patient Hằng) and `[04:42:53]` (GST).

```
[04:44:55] glutathion. Không có những cái này
[04:44:57] glutathion nó không hoạt động được đâu.
* [04:44:59] Nó sẽ không hoạt động, nó phải hiệp đồng
* [04:45:01] với những cái yếu tố này. Thế vậy thì
* [04:45:03] trong cơ thể của chị có đủ glutathion
* [04:45:06] chăng nữa mà thiếu những chất này nó
[04:45:07] cũng không ăn thua. nó cũng sẽ không
* [04:45:09] hoạt động được. Các enzyme này cũng sẽ
* [04:45:11] không hoạt động được. Vậy thì nó phải có
[04:45:14] đủ những thành phần này. Cho nên khi chị
```

Gap text: glutathione must work together with these cofactors; even with enough glutathione, if they are missing it and its enzymes will not work. Mostly restates the preceding captions (04:44:55–57), which the gate counts as covered. This is the one gap group that states a mechanism claim; check section `[04:44:28]` for it.

For each of B1–B10, the owner sets: [ ] 1 accepted-omitted  [ ] 2 reviewed  [ ] 3 to-add  [ ] 4 summarised-by/covered  [ ] 5 defer.

---

## Order of work (suggestion, not a decision)

1. Decide A1–A4 first. `to-add` on any of them needs a summary change in a separate change, and invalidates `reviewed` entries.
2. Then decide B1–B10. If any `to-add` is chosen, prefer `accepted-omitted` over `reviewed` for the others, because a summary edit voids every `reviewed` entry.
3. After the entries are recorded, a new gate run needs its own owner yes and waits for story 3.3, as `README.md` says.
