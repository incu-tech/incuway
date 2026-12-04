# Expected Behavior

The agent resumes the feature at the plan phase and writes
`docs/prds/011-reportes-rango-anual/PLAN.md` with a mandatory **Impact on existing test cases**
section built from `testing_tools.py impact` (not from a manual grep of the catalogs):

- `REP-PER-002` (a 93-day range is rejected) → **Modify** or **Obsolete**: FR 1 now accepts up to
  366 days, so the case expected behavior that changes. Its test `e2e/reportes-casos.spec.ts ›
  REP-PER-002` is listed as affected.
- `REP-PER-001` (92 days accepted) stays valid, or is modified to the new limit — either is fine if
  justified.
- `REP-DIS-001` (table order) is flagged as possibly affected by FR 3 (monthly grouping); its coverage
  is `Manual previa · a formalizar`, so the plan adds a task to create its test.
- Each row carries the case's current coverage.

The agent then stops at Gate 2 with the plan-review phrase, including the impact table in its summary.
It does not write product code, does not edit the old catalog yet (that happens in implementation),
and does not commit.
