# Beta Trial — Case 3: Fleet worker via MCP

Date: 2027-01-01. Plan: docs/beta-trials/PLAN.md (criteria fixed in advance).
Code under test: nrupala/agentic-os main 6d9a834d, shipped MCP server
(`agentic_os.omega.mcp_server`, stdio transport), live Gemini via vault
surrogate. The objective was submitted by a separate client process over a
real stdio subprocess boundary — no in-process calls.

## Verdict: PASS (on re-run; first attempt failed on a harness defect — below)

## What was run
Driver `run_case3_client.py` spawned the server (`run_case3_server.py`
wrapper, surrogate patch active inside the server process) and spoke
JSON-RPC: `initialize`, `notifications/initialized`, `tools/call
omega_run_objective` with a real file objective (create `fleet_proof.txt`
containing exactly `OMEGACODE-MCP-E2E\n`, then verify it), then
`tools/call omega_read_ledger` and `resources/read omega://ledger/{run_id}`
for the same run.

Passing run: `runs/case3-20270101-083722/`, run_id `48de5f9e8999` —
status PASS, 1 iteration, 21.7 s end to end.

## Evidence
- Tool call returned a completed run: `isError: false`,
  payload `{status: PASS, iterations: 1, workspace: …/48de5f9e8999}`.
- Artifact verified on disk byte-exact: `fleet_proof.txt` ==
  `b"OMEGACODE-MCP-E2E\n"`.
- Ledger readable for the run both ways: `omega_read_ledger` returned
  summary+entries (0 entries — a clean one-shot run records no failures,
  so no `.omega_ledger.json` is written; known engine behaviour), and
  `resources/read omega://ledger/48de5f9e8999` returned non-empty
  markdown.
- Machine report: `runs/case3-20270101-083722/trial-report.json`.

## First attempt — failed, harness defect (not a product failure)
Attempt 1 (`runs/case3-20270101-083641/`, run_id `b7988ed2dd11`) HALTED
after 6 iterations with no artifact. Ledger diagnosis: every iteration
failed in `thought_provider` with `SSL: WRONG_VERSION_NUMBER` — my client
had spawned the server with a stripped environment (PATH only), dropping
the sandbox egress-proxy variables, so the server's Gemini calls hit the
intercept proxy without proxy configuration. The engine behaved as
designed under total provider failure: it recorded each failure in the
ledger and halted at the iteration cap instead of looping forever or
claiming success. Fixed the harness (full parent environment), re-ran,
PASS above.

## Failure modes / observations for the Gemini review
- A fleet consumer gets a correct, honest HALTED (never a false PASS)
  when the model provider is unreachable — good failure posture.
- Provider transport errors are recorded under the generic action name
  `thought_provider` with the raw SSL message; a consumer reading the
  ledger cannot distinguish "provider down" from "task failing" without
  reading the message text. A typed failure class would help fleet use.
