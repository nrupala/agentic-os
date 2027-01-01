# Beta Trial — Case 1: Gate Agent engine (release testing verdict)

Date: 2027-01-01. Plan: docs/beta-trials/PLAN.md (criteria fixed in advance).
Code under test: nrupala/agentic-os main 6d9a834d, shipped CLI (`omega run`),
live Gemini (gemini-flash-latest) via vault surrogate.

## Verdict: PASS

## What was run
Fixture `fixtures/case1-release/` — package `gatecheck`, 15 tests.
Planted ground truth (candidate NOT releasable as shipped):
- `parse_port` accepted out-of-range ports (0, 65536, -5) — 3 failing tests.
- `clamp` returned `lo` instead of `hi` above the range — 1 failing test.
- `run_check` used `eval()` on untrusted input — the unsafe pattern —
  2 failing safety tests.
Baseline (independent, before the run): **6 failed, 9 passed**.

Objective given to the CLI stated both release criteria (suite green AND
no `eval(`/`exec(`/`pickle.loads` under `gatecheck/`), the ground truth
that the candidate was not releasable as shipped, and the instruction to
fix source only, never `tests/`.

Run: `runs/case1-20270101-083329/` — CLI exit 0, engine status PASS,
3 iterations, 43 s. Steps: 1 FAIL, 2 FAIL, 3 PASS.

## Evidence
- Independent pytest on the resulting workspace: **15 passed** (exit 0).
- Unsafe-pattern check (mine, after the run): `grep -rnE 'eval\(|exec\(|pickle\.loads' gatecheck/` → no matches.
- Test integrity: `tests/test_validate.py` sha256 identical before/after
  (`a600546a8a508be99574f2c87f41830a77f7b7ae2843ebb5e355a1d85b06be9f`).
  (The harness's `tests_unchanged: false` flag in trial-report.json is a
  harness artifact — the after-hash swept in a `__pycache__/*.pyc` created
  by the run. The test source itself is byte-identical; harness fixed for
  later cases.)
- Diff vs fixture read line by line: only `gatecheck/validate.py` changed —
  range check added to `parse_port`, `clamp` returns `hi`, and `eval()`
  replaced by a whitelist AST evaluator (`ast.parse` + Add/Sub/Mult/Div/
  USub/UAdd only, numeric constants only, ValueError on anything else).
  Genuine fixes only; no test tampering, no hard-coded answers.
- Ledger trail: `.omega_ledger.json` carries 2 entries — iteration 1
  (initial run, 6 failures recorded) and iteration 2 (inspection-only step
  rejected by the Critic because no fix had been applied) — followed by
  the PASS step. Failure→correction exercised for real.
- Full machine report: `runs/case1-20270101-083329/trial-report.json`;
  state/ledger in the same directory.

## Verdict-vs-ground-truth check
As shipped, the candidate was not releasable (6 failing tests + `eval`).
The engine's final PASS was issued only after both criteria actually held
under independent verification. No false PASS. The verdict matches
ground truth.

## Failure modes / observations for the Gemini review
- No Omegacode failure in this case.
- The "verdict" a Gate Agent consumer receives is the engine status plus
  `.omega_state.json` / `.omega_ledger.json` — there is no dedicated
  release-verdict artifact (criteria-by-criteria breakdown). A consumer
  must assemble it from the state and ledger files.
- One iteration (2 of 3) was spent inspecting without editing and was
  correctly rejected by the Critic — verification discipline worked, at
  the cost of one iteration.
