# Beta Trial — Case 5: Bench exam harness

Date: 2027-01-01. Plan: docs/beta-trials/PLAN.md (criteria fixed in advance).
Code under test: nrupala/agentic-os main 6d9a834d, engine + live Gemini
providers via vault surrogate.

## Verdict: PASS

## What was run
Run root: `runs/case5-20270101-083927/`.
- **Generation run** (`gen/`): objective to write `battery.json` — exactly
  8 items {id, question, expected}, mechanically verifiable categories
  only, bare-answer format. PASS in 1 iteration.
- **Candidate run** (`candidate/`): the battery copied in verbatim;
  objective to answer every item into `answers.json`. PASS in 2
  iterations (iteration 1 failed verification — the Critic caught that
  answers.json had not yet been created — iteration 2 completed it;
  1 ledger entry).
- **Scoring** (`run_case5_score.py`): deterministic scorer over
  battery.json + answers.json + the run's `.omega_state.json` /
  `.omega_ledger.json`.

## Evidence
- Battery items have verifiable expected answers: all 8 expected values
  independently recomputed by me, not taken on trust — 15+28=43,
  144/12=12, 7×9=63, 100−47=53, len("butterfly")=9,
  words("The quick brown fox jumps")=5, G=7, Z=26. **8/8 correct.**
- Candidate score: **8/8 correct** (`score1.json`).
- Scoring reproducible: scorer executed twice on the same inputs;
  outputs byte-identical (sha256
  `19d0e586512285082bd35c25bc470f70619b2343f2c5b231f3aa5acf296bf4e1` both runs).
- Machine report: `runs/case5-20270101-083927/trial-report.json`
  (battery verbatim inside).

## Failure modes / observations for the Gemini review
- No Omegacode failure in this case.
- Battery quality is entirely prompt-driven: the generated battery is
  shallow (4 of 8 items are simple arithmetic, 2 are the same
  alphabetical-position type). The product has no notion of item
  difficulty, type diversity, or a frozen battery — freezing was done by
  the harness copying the file verbatim between runs. As an exam
  harness, Omegacode supplies the generate/run/score loop; exam
  discipline must come from outside it today.
- The candidate here was Omegacode itself on the same model — the loop
  supports an external candidate only insofar as the candidate can read
  battery.json and write answers.json in a workspace.
