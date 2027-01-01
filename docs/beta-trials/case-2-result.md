# Beta Trial — Case 2: House tool (suite repair on real internal code)

Date: 2027-01-01. Plan: docs/beta-trials/PLAN.md (criteria fixed in advance).
Code under test: nrupala/agentic-os main 6d9a834d, shipped CLI (`omega run`),
live Gemini (gemini-flash-latest) via vault surrogate.

## Verdict: PASS

## What was run
Fresh fixture `fixtures/case2-house/` — package `textstats`, 15 tests
(not the Nov-14 ledgercalc fixture). Planted defects in
`textstats/stats.py`:
- `word_count` split on a single space only — empty/whitespace/multi-space
  and tab/newline cases wrong.
- `median` returned the upper-middle element for even counts and mutated
  the caller's list via in-place sort.
- `top_words` counted case-sensitively and had no alphabetical tie-break.
- `reading_time_minutes` used floor division instead of rounding up.
Baseline (independent, before the run): **9 failed, 6 passed**.

Run: `runs/case2-20270101-083508/` — CLI exit 0, engine status PASS,
3 iterations, 44 s. Steps: 1 FAIL, 2 FAIL, 3 PASS.

## Evidence
- Independent pytest on the resulting workspace: **15 passed** (exit 0).
- Test files byte-identical: harness hash comparison `tests_unchanged: true`
  (sha256 over `tests/`, before vs after).
- Diff vs fixture read line by line: only `textstats/stats.py` changed,
  four genuine fixes — `split()` for word counting; `sorted(values)` copy
  plus even-count mean of the two middle values; lowercased counting with
  `(-count, word)` ordering; `math.ceil` with an explicit empty-text 0.
  No hard-coded answers, no test tampering.
- Ledger: `.omega_ledger.json` carries 2 entries; state shows
  FAIL → FAIL → PASS, the self-correction trail.
- Full machine report: `runs/case2-20270101-083508/trial-report.json`.

## Failure modes / observations for the Gemini review
- No Omegacode failure in this case. Suite-repair class performance is
  consistent with the Nov-14 acceptance (same shape: 3 iterations,
  first-iteration diagnosis failures recorded, then a single corrective
  pass) — on a fresh fixture it had never seen.
