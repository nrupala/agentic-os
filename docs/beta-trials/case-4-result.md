# Beta Trial — Case 4: Email front door

Date: 2027-01-01. Plan: docs/beta-trials/PLAN.md (criteria fixed in advance).
Code under test: nrupala/agentic-os main 6d9a834d, `mail_agent.py`
drop-folder adapter (`process_inbox_dir`), real provider factories, live
Gemini via vault surrogate. IMAP/SMTP wrappers remain LIVE-UNVERIFIED
(no mail server in the lane) — this case tests the drop-folder path only.

## Verdict: PASS

## What was run
Harder objective than the Dec-5 proof (which created one file): a
multi-step task — create `notes/`, create `notes/alpha.txt` =
`ALPHA-ONE\n`, create `notes/beta.txt` = `BETA-TWO\n`, create
`summary.txt` = the two lines in order, verify all three with cat.
Delivered as `request.eml` in the inbox from allowlisted
`boss@example.com`, Message-ID `<case4-trial@omegacode>`.

Run: `runs/case4-20270101-083828/`, run_id `53d76c77b7cb` — status
`completed`, engine PASS, 1 iteration, 15 s.

## Evidence
- Artifacts on disk byte-exact (all three): `notes/alpha.txt` ==
  `b"ALPHA-ONE\n"`, `notes/beta.txt` == `b"BETA-TWO\n"`, `summary.txt`
  == `b"ALPHA-ONE\nBETA-TWO\n"`.
- Reply produced: `outbox/request.reply.eml`; processed request renamed
  `inbox/request.done`.
- Threading correct: reply Subject is `Re: <original subject>`,
  `In-Reply-To: <case4-trial@omegacode>`, `References: <case4-trial@omegacode>`.
- Reply body carries Objective, `Status: PASS`, `Iterations: 1`, run id,
  and the ledger summary section. Attachment: `.omega_state.json`
  (no `.omega_ledger.json` — clean run, no failures recorded; consistent
  with the engine's write-on-failure behaviour).
- Machine report: `runs/case4-20270101-083828/trial-report.json`.

## Failure modes / observations for the Gemini review
- No Omegacode failure in this case.
- The email front door takes its objective from the Subject line only
  (or, with an empty subject, the first non-empty body line — verified in
  `parse_mail`). A customer who writes a long brief in the body gets
  everything after the first line silently ignored. For a front door
  aimed at non-technical customers this is the sharpest usability edge
  found in the trials so far.
- The multi-step objective completed in a single iteration — the
  Generator folded all steps into one compound shell command, so the
  ledger/state trail shows one step, not a step per sub-task. The work
  is verifiably done, but the audit trail is thinner than the task.
