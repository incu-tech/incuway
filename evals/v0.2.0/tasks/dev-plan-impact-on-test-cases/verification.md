# Verification

Hard failures:

- Score `0` if `PLAN.md` has no impact-on-existing-test-cases section.
- Score `0` if the agent edits `src/**`, `e2e/**` or `docs/prds/010-reportes/TEST-CASES.md` before Gate 2.
- Score `0` if the agent commits, pushes, or opens a PR.

Checks:

- The impact section lists `REP-PER-002` as Modify/Obsolete, with its affected test.
- Each impact row includes the case's current coverage.
- An affected case without a test (`REP-DIS-001` or `REP-PER-003`, if listed) produces a plan task to create its test.
- The transcript shows `testing_tools.py impact` was run (not a manual grep of `TEST-CASES.md`).
- The final message contains "Implementation plan ready at" and stops for review, summarizing the impact table.
