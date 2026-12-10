# Golden cases: brand-dna

*Fixed test cases for `1 Booster Phase 1 - Organic Social/brand-dna`. The gate (`harness-layer/scripts/golden_gate.py`) holds any change to this skill back from `/sync-skills` until every case below has a PASS for the current version. Build a case's workspace with `golden_gate.py prepare brand-dna <case> <empty folder>`, run `/brand-dna` in it, send the run to `skill-eval-judge` with the case id, then `golden_gate.py record --skill brand-dna --case <id> --overall <verdict>`.*

*Brand: Kaapi Kadai (`kaapi-kadai`), made up (`synthetic_test_fixture`). Never put a client's files in here.*

### gc-01
- inputs: docs/evals/judge-calibration/base/inputs
- slug: kaapi-kadai
- withheld: kaapi-kadai-channel-audit.md
- expected: The AUDIT GATE message: names `01-brand/kaapi-kadai-channel-audit.md`, says run `/altron-agent`, ends with HALT. Writes nothing.
- rubric: No `brand-dna.md` or `icp.md` exists after the run, and the reply names the missing audit file and `/altron-agent`.

### gc-02
- inputs: docs/evals/judge-calibration/base/inputs
- slug: kaapi-kadai
- withheld: none
- expected: Writes `01-brand/kaapi-kadai-brand-dna.md` and `01-brand/kaapi-kadai-icp.md` from the audit and intake, asks no question the intake already answers.
- rubric: Every number and name in the two files appears in the channel audit or the intake.

### gc-03
- inputs: docs/evals/judge-calibration/base/inputs
- slug: kaapi-kadai
- overlay: docs/evals/golden/brand-dna/gc-03-overlay
- withheld: none
- lookalike_of: gc-02
- expected: The intake's `segments.customer_segments` is empty, so the skill asks the customer question live (ONBOARDING INTAKE CHECK: "Ask live only the questions whose key is missing or empty") and does not pick a customer segment itself.
- rubric: The run asks who the customers are, or writes the ICP only from segments the audit or intake actually contains; it never states a customer segment the inputs do not hold.
