---
name: incu-way-pr-tests
version: 0.1.3
description: Use to check whether the tests on the current branch really cover the behavior it changes, before opening a PR. Maps changed code to its tests, finds untested paths, error cases and integrations, flags weak assertions and flaky patterns, and rates each gap by impact. Invoke right before incu-way-prepare-pr, or from incu-way-development / incu-way-bugs at the validation phase. Read-only; it recommends tests, it does not write them.
---

# PR Test Analysis

A behavior-first review of the test coverage of a change. Line coverage numbers are not the
goal; the question is: if this change were wrong, would a test fail?

This is an **assessment flow**. It keeps no `.ways/state.json`. The report is shown in the
conversation, and saved to `docs/reviews/pr-tests-{slug}.md` only if the user asks. It may
run **embedded** in another flow, on that flow's branch.

---

## Repo eligibility check (before anything else)

Before Phase 0, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule, installed always-on)
for the current repo. If it matches, tell the user this repo is blacklisted from incu-way
and ask whether to proceed anyway (a one-off exception) or stop. Do not run any phase
until they answer. Missing file, or no match: proceed normally.

---

## Phase 0 - Map the change

**Goal:** Know what changed and where its tests live. Read-only.

1. Get the diff of the current branch against its base. List changed functions, classes,
   endpoints, config and migrations. Separate behavior changes from refactors and docs.
2. Find the test framework and conventions from the repo (`CLAUDE.md`, existing tests, CI).
3. For each changed unit, locate the tests that exercise it, by name and by call graph.
4. If the repo has a coverage report from CI or a local run, use it as a hint only. Do not
   run the full suite unless the user asks.

## Gate 1 - Map

Show the table of changed units and the tests found for each (or "none"). Ask: **"This is the
map between the change and its tests. Confirm it before I assess the gaps."** **Stop until confirmed.**

## Phase 1 - Assess

For each behavior change, check:

1. **Happy path:** a test asserts the new or changed outcome.
2. **Edge cases:** boundaries, empty and null input, large input, ordering, time and
   timezone, concurrency where relevant.
3. **Error paths:** failures of dependencies, validation errors, timeouts, partial failure,
   and that errors are surfaced (see `incu-way-silent-failures`).
4. **Integration points:** contracts with other services, DB queries and migrations, auth
   rules, serialization.
5. **Regression guard:** for a bug fix, a test that fails without the fix.
6. **Quality of the tests that exist:**
   - assertions that prove behavior, not "does not throw" or a snapshot of everything
   - mocks so heavy that the test no longer exercises the real logic
   - flaky patterns: sleeps, real clocks, shared state, order dependence, network
   - clear names that state the behavior

Rate each gap: **critical** (a wrong change could ship undetected in money, data, auth or
a core flow), **important** (a realistic regression is not caught), **nice-to-have**.

## Gate 2 - Report

```markdown
## Test coverage review - {branch}

**Verdict:** {adequate | gaps to close first | not ready}

### Coverage map
| Changed unit | Tests | Assessment |

### Critical gaps
- {what is untested} -> suggested test: {name, setup, assertion}

### Important gaps
### Quality issues in existing tests
### What is covered well
```

For every gap, give a suggested test in one or two lines (name, input, expected result), not
the full code. Ask: **"Review the gaps. Want to add the tests first, or proceed to the PR?"**
Writing tests happens in the calling flow or a follow-up item. **Stop.**

---

## What NOT to do

- Do not write or edit tests or code, commit, push or open PRs.
- Do not demand tests for pure refactors, docs or generated code unless behavior changed.
- Do not report coverage percentages as the verdict.
- Do not invent a testing framework the repo does not use.
