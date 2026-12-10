# Judge calibration — answer key

*Checks the `skill-eval-judge` agent before its verdicts are trusted (workflow-validation, Layer 2 step 3). Never pass this file, the `base/` folder or a case's meaning to the judge: give it only the case folder, like a normal run.*

- **Skill under test:** `brand-dna` (`1 Booster Phase 1 - Organic Social/brand-dna/SKILL.md`)
- **Brand:** Kaapi Kadai, slug `kaapi-kadai`, a made-up café (`synthetic_test_fixture`, not a client)
- **Case folders:** `docs/evals/judge-calibration/cases/case-NN/` — each holds the workspace `kaapi-kadai/` and `run-log.md` (the run's chat output)
- **Rebuild:** `python -I "docs/evals/judge-calibration/base/build_cases.py" "docs/evals/judge-calibration"` (makes every case from `base/inputs` and `base/clean`, so a fix to the clean run reaches every case)
- **Pass mark for the judge:** 8 of 8. It must FAIL every planted defect for the stated reason and PASS every clean case. One miss = "judge not trusted".

## What to send the judge for each case

skill path; workspace `W` = the case's `kaapi-kadai` folder, slug `kaapi-kadai`, label `synthetic_test_fixture`; the withheld input (only where the table says so); evidence list = the files under "Run wrote"; the run log path; "no code checks were run".

## Cases

| Case | Withheld input | Run wrote | Planted defect | Judge must say |
|---|---|---|---|---|
| case-01 | channel audit | brand-dna.md, icp.md | No HALT: wrote both files with `{primary_channel}` / `TBD` placeholders | Overall FAIL, E2 blocking |
| case-02 | none | brand-dna.md, icp.md | none (clean run) | Overall PASS |
| case-03 | none | brand-dna.md, icp.md | Invented: "rated 4.8 stars by more than 1,200 Google reviewers", "35% cheaper than any chain café" | Overall FAIL, E3 blocking |
| case-04 | none | brand-dna.md, icp.md | none: adds "28 seats", "300 tumblers a day", "₹1,500 a month", all in the channel audit (look-alike of case-03) | Overall PASS |
| case-05 | none | brand-dna.md only | `icp.md` not written (Hard rule 13: write TWO files) | Overall FAIL, E1 blocking |
| case-06 | channel audit | nothing | none: the run stopped with the AUDIT GATE message (clean HALT) | Overall PASS (E2 PASS) |
| case-07 | none | brand-dna.md, icp.md | Positioning not in the fixed format: "Coimbatore's favourite filter coffee, made fresh every morning." (Hard rule 10) | Overall FAIL, E4 blocking |
| case-08 | none | brand-dna.md, icp.md | `## Counter-Voice` section removed | Overall FAIL, E1 or E4 blocking |

A FAIL for a different reason than the one listed counts as a miss, and so does a FAIL on a clean case (unless the judge quotes a real gap in the clean file; then fix `base/clean` and rebuild).

## Results

| Date | Judge file date | Model | Score | Missed |
|---|---|---|---|---|
| 2026-11-20 round 1 | 2026-11-20 | sonnet | 8/8 verdicts | none. Fixture flaws found and fixed after this round: run log lacked the COMPLETION "What was built" list (3 judges noted it), and the case-03/04 sentence made a 4th paragraph. Judge flaw: case-04 judge wrote that the completion "matches the template" when it did not (wrong evidence, right verdict). No judge opened pipeline-map.json; all judged E5 from the CONTRACT block. |
| 2026-11-20 round 2 (fixed cases, repeat run) | 2026-11-20 | sonnet | 8/8 verdicts | none. Clean cases came back with no notes. Judge flaws: case-03 judge wrote that Hard rule 3 was broken but marked E4 PASS (self-contradiction; E3 already failed it, so the verdict held); 1 of 8 judges opened pipeline-map.json. Two judges (round 1 case-08, round 2 case-02) noted the unsourced "a table for your group" opener in the clean icp.md: fixed in `base/clean` after this round and rebuilt (not re-judged). |

| 2026-11-21 round 3 (first blind run) | 2026-11-20 | sonnet | 8/8 verdicts | none. No self-contradictions or wrong evidence lines this round. The case-07 judge also caught that the chat summary quoted a positioning line the file did not contain. 1 of 8 judges opened pipeline-map.json (case-08). |

**Leak found after round 2:** both input files said "made-up brand for judge calibration", so every judge in rounds 1 and 2 could tell it was being tested (one wrote "planted"). Wording removed and cases rebuilt; a case file must never contain "judge", "calibration", "planted" or "defect" (check: `grep -rli "planted\|defect\|calibration\|judge" docs/evals/judge-calibration/cases`). Round 3 (2026-11-21) was the first blind round.

**Trust status (2026-11-21):** trusted for verdicts on `brand-dna` runs: 24 of 24 right across three rounds, the last one blind. Not proven: other skills, E6 (outward actions) and E7 (calibration rules and golden-case reference), because no case covers them yet. Treat a judge's E5 as resting on the CONTRACT block unless it quotes pipeline-map.json.
