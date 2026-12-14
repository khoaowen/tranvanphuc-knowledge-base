# Ticket 2.8 decision brief, V-Qfwjo28Zg (draft, not yet decided)

**Verdict of all 4 runs: fail.** No run is pass; `coverage_complete` false in all. Nothing here changes that. V-Qfwjo28Zg stays blocked, publishable false.

Reviewed file: applied `summary.md`, SHA-256 `8c910a25a0edc763e885db855c5d930fe4955ed061129dffcd46112366660979`. IDs are final-file IDs; run-6 ID = this ID minus 1 for IDs above c191.

| Run | Model | Fail | Concerns | Omissions |
|---|---|---|---|---|
| codex1 | gpt-6.1-sol | 11 | 2 | 8 |
| codex2 | gpt-6.1-sol | 9 | 2 | 5 |
| opus1 | claude-opus-5-5 (alias opus) | 11 | 10 | 10 |
| opus2 | claude-opus-5-5 (alias opus) | 9 | 9 | 8 |

Opus cost logged in raw-replies.jsonl: $23.96 over 32 calls (excludes the first unwrapped attempt and the resumed-run cache hits; Codex cost not visible).

Opus replies came wrapped in a markdown fence; `claude-json-wrapper.py` strips only the fence (raw replies logged). `scripts/` unchanged.

## Failing claims (16)

| ID | Runs failing | Previously accepted (run 6) | Summary text | Finding (first failing run) | Your decision |
|---|---|---|---|---|---|
| c101 | opus1, opus2 (2/4) | no | Glutathion được chọn làm chủ đề chính của số hôm nay. | no transcript evidence found in any chunk  | KEEP: owner agrees with evidence discussed in session. |
| c113 | codex1, codex2, opus1 (3/4) | yes | Họ nói đã hết đau cột sống, xương cổ, xương đùi và xương quai xanh, và không còn tê nửa người bên trái. | Transcript ghi “xương cổ đùi”, tức một vị trí giải phẫu; nhận định tách thành “xương cổ” và “xương đùi”, làm thay đổi vị trí đau. Quote: Tôi nhận thấy mình không còn bị đau cột sống, xương cổ đùi và xương quai xanh nữa. Những nơi mà trước đây đau đến mức tôi từng tưởng như là mình bị ung thư xươn | KEEP (owner, 2026-11-16, same reason as run 6): Owner ruling (human-decisions.md, c111): "xương cổ, xương đùi" is right; transcript has "xương cổ đùi". Summary unchanged. |
| c152 | opus1, opus2 (2/4) | no | Họ kể vẫn còn nhịp tim nhanh và thỉnh thoảng bị bóng đè khi ngủ. | The transcript says the heart rate is fast only 'đôi lúc' (at times). The claim drops this hedge and says the fast heart rate persists, keeping 'thỉnh thoảng' only for the sleep paralysis. Quote: cảm xúc. Nhịp tim đôi lúc bị nhanh và | FIX: restore đôi lúc for heart rate in candidate summary.md. |
| c313 | codex1 (1/4) | no | Có người chỉ cần khoảng 500 đến 600 UI, có người lên tới 6.000 đến 7.000 UI (hai con số này là xác nhận của người duyệt; phiên âm chỉ ghi "5 600" và "6 7000"), nhưng đại đa số mọi người là con số trên | Có các số phiên âm và nhận định đa số quanh 2.000 UI. Phần này không chứng thực xác nhận bên ngoài của người duyệt về cách giải mã chính xác hai khoảng liều. Quote: Có người chỉ có 5 600 UI đã đủ rồi nhưng có người lên tới 6 7000 UI cơ. >> Vâng. >> Nhưng đại đa số mọi người là con số trên dưới 2000 UI. | KEEP: owner agrees with evidence discussed in session. |
| c382 | codex1, codex2 (2/4) | yes | Ông so sánh với quy chuẩn tham chiếu của nhiều quốc gia phát triển như Nhật Bản (xác nhận của người duyệt; phiên âm không chứa), nơi giới hạn trên thường được mở rộng lên tới 1000 hoặc thậm chí 1500 p | Có so sánh các ngưỡng 1000–1500 và kết luận an toàn. Phiên âm chỉ ghi “như bản”, không xác nhận rõ tên Nhật Bản hoặc ghi chú xác nhận của người duyệt. Quote: Nếu so sánh với quy chuẩn tham chiếu của nhiều quốc gia phát triển như bản, nơi giới hạn trên của vitamin P12 thường được mở rộng lên tới 1000 picog [âm nhạc] m | KEEP (owner, 2026-11-16, same reason as run 6): Owner confirmed Nhật Bản (human-decisions.md, c377); disclosed in the text. Summary unchanged. |
| c406 | codex1, codex2, opus1, opus2 (4/4) | no | Bác sĩ nói việc học lại cách thở là chìa khóa để mở lại luồng không khí cho tế bào. | Nội dung được hỗ trợ, nhưng đây là Khánh Lành đọc bản nhận xét do bác sĩ viết, không phải lời bác sĩ trực tiếp nói. Quote: Việc học lại cách thở chính là chìa khóa sinh tử để mở lại cánh cửa không khí cho từng [âm nhạc] tế bào. | KEEP (owner, 2026-11-16). Dr. Phúc says at 03:43:52-03:44:00 that he wrote the note Khánh Lành read ("bản nhận xét sức khỏe toàn diện … mà tôi viết tặng bác Lương Trắc Nghiêm"), so "Bác sĩ nói" is defensible. Summary unchanged. |
| c417 | codex1, codex2, opus1, opus2 (4/4) | no | Bác sĩ nói cơ thể không thể sửa chữa bằng thuốc cấp tính mà cần chữa lành từ nền tảng tế bào, bằng nguyên liệu đầy đủ, kiên trì và chuẩn xác. | Nội dung đúng với bản nhận xét do bác sĩ viết, nhưng người đọc đoạn này là Khánh Lành, không phải bác sĩ trực tiếp nói. Quote: Để tái cấu trúc lại bộ máy sinh học đã suy kiệt, chúng ta không thể đi sửa chữa từng chi tiết vụn vặt bằng thuốc cấp tính mà phải đi chữa lành từng nền tảng tế  | KEEP (owner, 2026-11-16). Dr. Phúc says at 03:43:52-03:44:00 that he wrote the note Khánh Lành read ("bản nhận xét sức khỏe toàn diện … mà tôi viết tặng bác Lương Trắc Nghiêm"), so "Bác sĩ nói" is defensible. Summary unchanged. |
| c419 | codex1, codex2, opus1, opus2 (4/4) | no | Bác sĩ nhấn mạnh đây không phải những viên thuốc rời rạc mà là một tập hợp các viên gạch sinh học. | Đúng nội dung bản nhận xét do bác sĩ viết, nhưng đoạn này được Khánh Lành đọc, không phải bác sĩ trực tiếp nói. Quote: Đừng coi đây là những viên thuốc rời dạc mà hãy hiểu rằng bảy nhóm vi chất này chính là dòng nhựa sống toàn diện là tập hợp những viên gạch sinh học nguyên bản | KEEP (owner, 2026-11-16). Dr. Phúc says at 03:43:52-03:44:00 that he wrote the note Khánh Lành read ("bản nhận xét sức khỏe toàn diện … mà tôi viết tặng bác Lương Trắc Nghiêm"), so "Bác sĩ nói" is defensible. Summary unchanged. |
| c434 | opus1, opus2 (2/4) | no | Theo transcript, gốc tự do phá vỡ ba thành phần chính là màng tế bào, protein và ADN. | no transcript evidence found in any chunk  | KEEP: owner agrees with evidence discussed in session; no content correction. c434 attribution wording changed separately under owner style rule. |
| c469 | codex1, codex2, opus1 (3/4) | yes | Ông nêu bác Lương Trắc Nghiên (bác sĩ ở đây nói quê Hải Dương; hồ sơ bác đọc ở các phần trên ghi Hưng Yên) làm mẫu, với các xét nghiệm sắt, vitamin, chức năng máu cơ bản và CT. | Có lời bác sĩ nói quê Hải Dương và dùng hồ sơ làm mẫu; phần hồ sơ trước ghi Hưng Yên không nằm trong slice. Quote: hãy học hỏi theo bác Nghiê đó là quê bác ở Hải Dương con cháu đã đưa đi khám xét rất đầy đủ các thông tin. Xét nghiệm về sắt đầy đủ, xét nghiệm về vitamin đầy đ | KEEP (owner, 2026-11-16, same reason as run 6): Speakers disagree (Hải Dương / Hưng Yên) and the summary discloses both; the earlier record is outside the gate chunk. Summary unchanged. |
| c488 | codex1 (1/4) | no | Hai glutathion hỏng sẽ khóa vào nhau tạo thành GSSG. | Có hai glutathion hỏng khóa vào nhau. Ký hiệu được phiên âm không nhất quán: ở đây là “GSGS”, đoạn sau tách thành “GS” và “SG”, nên chưa xác nhận chắc cách ghi GSSG. Quote: cả hai kìm này đều hỏng thì các mũi kìm nó đám vào nhau tạm thời để tạo nên một cái phức hợp gọi là GSGS. | KEEP: owner agrees with evidence discussed in session. |
| c489 | codex1, codex2, opus1, opus2 (4/4) | yes | Ghi chú: GSSG là xác nhận của người duyệt; phiên âm không chứa (phiên âm ghi "GSGS"). | no transcript evidence found in any chunk  | KEEP (owner, 2026-11-16, same reason as run 6): Editorial note for the owner GSSG correction (human-decisions.md, c471); no transcript quote by design. Summary unchanged. |
| c492 | codex1, codex2 (2/4) | yes | Ghi chú: NADPH là xác nhận của người duyệt; phiên âm không ghi đúng "NADPH"; có "NA"/"DPH" ngắt dòng và "NADH". | Xác nhận bản phiên âm có NA/DPH và NADH; việc người duyệt xác nhận NADPH là thông tin ngoài slice. Quote: nó cần phải cung cấp năng lượng là NA DPH. Đây là cái năng lượng mà nó sinh ra ở trong quá trình hô hớp tế bào, tức là quá trình chu trình CRP để nó tạo ra năng | KEEP (owner, 2026-11-16, same reason as run 6): Editorial note for the owner NADPH confirmation (human-decisions.md, c473); transcript half confirmed. Summary unchanged. |
| c529 | opus1, opus2 (2/4) | yes | Bác sĩ không nêu rõ liều hay điều kiện cụ thể. | no transcript evidence found in any chunk  | KEEP (owner, 2026-11-16, same reason as run 6): Absence-of-detail caveat, owner-approved (c277); a quote cannot prove a negative. Summary unchanged. |
| c541 | opus1, opus2 (2/4) | no | Bác sĩ cho rằng người xem cần có kiến thức để tự làm chủ sức khỏe của mình. | no transcript evidence found in any chunk  | KEEP: owner agrees with evidence discussed in session. |
| c568 | codex1, codex2 (2/4) | yes | Ghi chú của người tóm tắt (không phải nội dung chương trình): đây là cách nói trong bản phiên âm, nên người xem nên đối chiếu lại nếu cần. | no transcript evidence found in any chunk  | KEEP (owner, 2026-11-16, same reason as run 6): Summarizer note (human-decisions.md, c541); no transcript quote by design. Summary unchanged. |

## Concerns and omissions raised by 2 or more runs

7 items repeated across runs (matched on the first 50 characters of the quote or topic; weak matching).
- concern [codex1, codex2]: c406, c417 và c419 diễn đạt như lời bác sĩ trực tiếp nói, trong khi các đoạn tương ứng do Khánh Lành đọc. Bác sĩ xác nhận mình là tác giả bản nhận xét, nên vấn đề nằm ở cách xác định người phát ngôn trực tiếp.
- omission [codex1, codex2]: Bác sĩ khẳng định glutathion giúp thoát khỏi bệnh hiểm nghèo, bệnh mạn tính nguy hiểm và tránh ung thư.
- omission [codex1, codex2]: Các biểu hiện được phần nhận xét gắn với rối loạn tế bào máu: chóng mặt khi đứng dậy, tay chân lạnh, da nhợt và hụt hơi.
- concern [opus1, opus2]: c113 turns 'xương cổ đùi' (probably the femoral neck) into separate neck and thigh bones, which may add neck pain the viewer never mentioned.
- concern [opus1, opus2]: The summary says 'Bác sĩ nói' for several statements (c406, c417, c419), but in this part they come from a read health letter whose narrator speaks in the first person. Nearby claims describe the same material as 'Phần n
- concern [opus1, opus2]: c554 turns the loose wording about children with fever or some drugs being given under the tongue into the more specific "thuốc hạ sốt cho trẻ em".
- omission [opus1, opus2]: Symptoms linked to the blood abnormalities: dizziness on standing, constantly cold hands and feet, pale dry skin, shortness of breath

## Decision options per item
fix (edit a new summary in regenerated-2.8, never the applied file), keep, or accept with a reason. A pass cannot come from acceptance.

## Candidate wording change (owner requested)
Never use “Theo transcript” in public summaries; preference persisted in agent memory. Eight occurrences replaced in candidate summary.md with speaker/document attribution; c152 qualifier restored. Original review snapshots and videos/ unchanged. Candidate has a new SHA and no gate review.
