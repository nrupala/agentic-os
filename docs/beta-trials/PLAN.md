# Omegacode Beta Trials — Plan (Director consented 2027-01-01)

Purpose: evidence, per use case, of how Omegacode performs today and where it
falls short — so the follow-on Gemini review works from findings, not opinion.
Order: trials first (Arjun's lane), then Gemini reviews the evidence and names
improvements to Omegacode itself, per case.

Criteria are fixed in advance. A case passes only on observed behaviour +
artifact read-back, never on a status line alone (Nov-14 lesson).

## Case 1 — Gate Agent engine (release testing verdict)
Fixture: a small release candidate with planted defects (failing tests +
one unsafe pattern). Omegacode runs the check/fix loop against stated
release criteria.
Pass: verdict matches ground truth; ledger trail shows failure→correction;
no test files modified (sha256 before/after).

## Case 2 — House tool (suite repair on real internal code)
Fixture: a fresh broken-suite target (not the Nov-14 ledgercalc fixture).
Pass: independent pytest all-pass after the run; diff = genuine fixes only;
test files byte-identical.

## Case 3 — Fleet worker via MCP
Route: a real objective submitted through the MCP server (stdio transport),
not in-process calls.
Pass: tool call returns a completed run; artifact verified on disk; ledger
resource readable for the run.

## Case 4 — Email front door
Route: .eml drop-folder adapter, harder objective than the Dec-5 proof
(multi-step file task).
Pass: reply .eml produced, threaded, with ledger summary; artifact on disk
byte-exact. (IMAP/SMTP wrappers remain LIVE-UNVERIFIED — no mail server in
the lane; the drop-folder path is what this case tests.)

## Case 5 — Bench exam harness
Task: Omegacode generates a small known-answer battery (tasks with frozen
expected answers), runs one candidate task set, scores from the ledger.
Pass: battery items have verifiable expected answers; scoring reproducible
on a re-run of the same inputs.

## Case 6 — Kernel as a licensable product
Route: fresh clone outside the dev tree, install per README, run the CLI
smoke path with the real key.
Pass: clean-checkout install + CLI run PASS with artifact read-back;
licence files present (AGPL-3.0 + commercial rider, © 2351485 ALBERTA INC.).

## Close-out
Per case: result, evidence paths, failure modes. Then one Gemini brief
(complete, self-contained, per the standing complete-guidance rule) carrying
the findings; her improvement directions return to the Director with the
trial results.
