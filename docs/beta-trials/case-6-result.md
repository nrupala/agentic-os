# Beta Trial — Case 6: Kernel as a licensable product

Date: 2027-01-01. Plan: docs/beta-trials/PLAN.md (criteria fixed in advance).
Route: fresh clone outside the dev tree, install per README, CLI smoke
with the real key, licence files checked.

## Verdict: PARTIAL — run leg PASS, licence leg PASS, install leg FAIL

## What was run
Fresh `git clone https://github.com/nrupala/agentic-os` at
`runs/case6-20270101-084046/fresh-clone`, HEAD `622fab74` (current main;
the omega code in it is unchanged since 6d9a834d — intervening commits
are these trial records).

## Evidence — what passed
- Fresh-checkout suite: the clone's own `agentic_os/omega` tests run
  from the clean checkout: **16 passed**.
- CLI smoke with the real key (vault surrogate): the clone's own CLI
  (`cli.__file__` recorded inside the clone) ran the smoke objective —
  Status PASS, exit 0, 1 iteration — and the artifact
  `license_smoke.txt` read back byte-exact (`OMEGACODE-LICENSE-SMOKE\n`).
  Report: `runs/case6-20270101-084046/trial-report.json`.
- Licence files present and correct in the clone: `LICENSE` is the full
  AGPL-3.0 text; `LICENSE-COMMERCIAL.md` names **2351485 ALBERTA INC.**,
  requires a separate written agreement for non-AGPL use, and reserves
  all patent rights; `NOTICE` carries `Copyright © 2026 2351485 ALBERTA
  INC.`; the README licence section matches (© line + commercial route
  to info@aimlds.org).

## Evidence — what failed (the install leg)
- There is **no install path to follow**. The repo has no
  `pyproject.toml`, `setup.py`, or `setup.cfg`; nothing can be pip
  installed. `requirements.txt` belongs to the legacy stack
  (aider-chat, crawl4ai, …), not to the omega kernel.
- The README Quick Start documents only the legacy product
  (`python agentic-os.py --demo / --goal / --serve`). It never tells a
  reader how to run the Omegacode kernel: the `agentic_os.omega` CLI,
  its `GEMINI_API_KEY` requirement, and its run/ledger/memory commands
  appear nowhere in the install or usage path (the omega suite is
  mentioned once, in a test-suite inventory line).
- The smoke above ran only because the kernel is stdlib-only and the
  harness put the clone root on `sys.path` — knowledge a licensee
  following the README does not have.

## Failure modes / observations for the Gemini review
- The kernel itself is genuinely portable: clean checkout, suite green,
  live run green, no dev-tree dependence. The product around it is not
  yet licensable in practice: a buyer who clones the repo and follows
  the README reaches the legacy demo, never the kernel they licensed.
  Missing, in order: packaging (pyproject + console entry point),
  a README section for the omega CLI (install, GEMINI_API_KEY, the five
  endpoints), and a requirements story that matches the kernel
  (stdlib-only — which is a selling point worth stating).
- The repo root also still carries legacy material (Dockerfile,
  docker-compose.yml, docker/) alongside the kernel — a licensee cannot
  tell from the tree what the product is.
