# E2E playbook — [TODO: project name]

What this repo learned writing and debugging E2E tests. Read it before writing or debugging an E2E
test; add to it whenever something costs you time. The general rules that hold in any repo are in the
`incu-way-test-cycle` skill (`references/e2e-principles.md`); this file is only for this project.

Commands come from `.ways/testing.yaml` (`commands.e2e`, `commands.e2e_single`); do not copy them here.

## Infrastructure
[TODO: how the isolated database is started, ports, what the guard checks, known start-up quirks and
how to retry them, how test users get their credentials.]

## Test data
[TODO: fixture files, fixed dates/weeks used, helpers for URLs, what must be inserted directly because
the UI cannot create it, database constraints to remember.]

## Locators
[TODO: locators that failed and their replacement, component-library selectors (charts, tables,
dialogs), test-id conventions.]

## Regression
[TODO: how to disable a fix temporarily and run only its tests; anything specific to this repo.]

## Evidence
[TODO: where screenshots go, viewport and waiting rules so they are not empty, temporary specs.]

## Related unit tests
[TODO: mocks needed in the unit environment, where to put logic that framework entry files cannot
export, mutation-testing notes.]
