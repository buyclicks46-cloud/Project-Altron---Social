# Check sheet: brand-research

**Files on the slip:** `01-brand/_research/brand-research/findings.md`, and `01-brand/{slug}-icp.md` because this step adds rows to it. Put the ICP on the slip even when nothing was added.
**Sources:** in `01-brand/_research/brand-research/`: `evidence.json` (what people wrote), `tags.json` (which item was counted under which complaint), `plan.json`. The ICP before this step: the newest `{slug}-icp.before-brand-research-{date}.md` beside it.

**Not run:** when `findings.md` says `Not run: {reason}`, that is a correct result. Then only check that the ICP got no review rows or counts from this step. Points 1 to 5 do not apply.

1. **The counts are right.** For each complaint in `findings.md`: the items listed in `tags.json` exist in `evidence.json`; their number, and the number of different businesses (or threads), are the numbers in the table.
2. **The tagged words really say it.** Read each counted item. It must tell that this complaint happened to the writer. Praise, a wish, a question, a student or staff review, or a different complaint is not evidence. One wrongly counted item is a fault: it moves the count.
3. **Phrases and amounts are real.** Each phrase under `## Notes` stands word for word in an evidence item (capital letters and end punctuation do not matter). Each amount stands in one.
4. **The ICP rows match the findings.** Each row this step added or changed has the same complaint, count, number of businesses and strength as the findings. A new row from a complaint marked weak needs at least 2 items.
5. **Nothing else in the ICP changed** against the version before: no row lost, renumbered or reworded, no other section touched. No earlier version found: a note, not a fault.
6. **Nobody is named.** No business, reviewer or author in `findings.md` or in the ICP rows.
7. **It is about this brand's buyer**: the plan's category and cities fit the intake, and the evidence was really collected (evidence marked as fixture or test data does not belong in a client's files).
