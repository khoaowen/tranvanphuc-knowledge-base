# 2.9j candidate (not gated, not applied, V-Qfwjo28Zg stays blocked)

- Source: `regenerated-2.9i/summary.md` (SHA `94e1357dbbbef00b7f3eae61c942f804d37effbc8ffe40bc47823c93f2685fe8`), unchanged except for one line.
- Single change, line 135 (section [01:00:47]), claim c090 from gate run 8. The owner chose option (a), a verbatim quote, on 2026-12-08.
  - Before: "Quá trình cảm tử này sau đó tạo ra một loạt gốc tự do, và gốc tự do ban đầu tấn công nhưng không đủ để chống trả lại."
  - After: "Bác sĩ nói “cái quá trình cảm tử này nó sẽ tạo thành một loạt gốc tự do. Tiếp nữa là bản thân gốc tự do tấn công nhưng cái này không đủ để chống trả lại”, và khi đó đến bước hai, đội đặc nhiệm."
  - Verbatim check (2.8 AC3): the quoted text matches the transcript (SHA `dedb6e4d…76e4`) word for word once caption line breaks are joined. It sits in the 01:01:57–01:02:12 window and occurs exactly once in the whole transcript. The quote keeps the source's ambiguity about "cái này". "ban đầu" is gone. No medical content goes beyond the transcript.
  - `diff` against 2.9i: exactly one line differs (135).
- Candidate SHA-256: `12ae791923a36d2c49ce91ec342817b693cee1972c244f3dd7cd9d30b6e148d7`.
- The claim extractor splits the quote at its inner period, so the file now has 590 claims (2.9i had 589). Every claim ID after c089 moves up by one.
- `annotations.json`: the same 11 entries (ann-001..ann-011). Anchors, rationales and transcript_refs are unchanged. `summary_sha256` is rebound to `12ae7919…48d7` at the top and in every approval. The owner re-approved all 11 against this SHA on 2026-12-08 (`approved_at` 2026-12-08T21:11:01+00:00). `owner_gate.validate_ledger` with `review_summaries.extract_claims`: 11 valid, 0 errors. Ledger SHA-256 `145864ca8a5655d3725414790eaef27b5213de1a7b78ad096cfe7cde805fd45f`.
- Not gated, not applied, V-Qfwjo28Zg stays blocked. No gate run is authorised. A future run needs its own owner yes and waits until story 3.3 is built. `videos/` stays at `8c910a25…0979`.
