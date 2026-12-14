---
name: incu-way-simplify
version: 0.1.2
description: Use to simplify the code changed on the current branch without changing its behavior - extract deeply nested logic, replace tangled conditionals with early returns, remove dead code, unused imports, stray debug output and commented-out code, consolidate duplication, unwind single-use abstractions. Proposes a list of equivalent changes, applies only the ones the user confirms, and proves behavior is unchanged by running the tests. Invoke after the implementation is done and before incu-way-prepare-pr, or from incu-way-development at the validation phase.
---

# Behavior-Preserving Simplification

A gated cleanup of the code **changed on the current branch**. The rule that governs everything:
**behavior must not change.** If a simplification cannot be shown equivalent, it is not done.

This is an **assessment-and-edit flow**. It keeps no `.ways/state.json`. It edits files in the
working tree after confirmation, and never commits, pushes or opens PRs. Persistence goes
through `incu-way-prepare-pr`. It runs **embedded** in the caller's branch or worktree.

---

## Repo eligibility check (before anything else)

Before Phase 0, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule, installed always-on)
for the current repo. If it matches, tell the user this repo is blacklisted from incu-way
and ask whether to proceed anyway (a one-off exception) or stop. Do not run any phase
until they answer. Missing file, or no match: proceed normally.

---

## Phase 0 - Baseline

**Goal:** Know the starting state. Read-only.

1. Get the diff of the current branch against its base. Scope is the **changed files only**.
   Code outside the diff is not touched, even if it looks improvable.
2. Read how the repo is written (`CLAUDE.md`, linter and formatter config, neighboring files)
   so the result matches existing style.
3. Find the test, lint and type-check commands. Run them once and record the result. If the
   baseline is already red, stop and tell the user: equivalence cannot be proved on a red baseline.

## Gate 1 - Proposal

List each proposed change as one line: file, what changes, why it is equivalent. Group by kind:

- **Structure:** extract nested logic into named functions, early returns, async/await over callback chains
- **Readability:** clearer names, no nested ternaries, intermediate variables for long chains
- **Dead weight:** unused imports and code, commented-out code, stray debug output
- **Duplication:** consolidate repeated logic, unwind single-use abstractions

Mark any change that touches error handling, concurrency, ordering or numeric and money
arithmetic as **needs care**. Propose it only if the equivalence argument is airtight.
Ask: **"These are the simplifications I propose. Confirm which ones to apply."**
**Stop until the user answers.** Apply only what they confirm.

## Phase 1 - Apply and prove

1. Apply the confirmed changes in small steps.
2. After each group, run the tests, linter and type checker. Any new failure means revert
   that change and report it. Do not "fix forward".
3. Public signatures, return values, thrown errors, log output that other systems parse, and
   serialized formats must stay identical.

## Gate 2 - Result

Report: changes applied, changes skipped and why, and the before and after of tests, lint and
types. If a rename or move touched a public symbol, say so explicitly.
Ask: **"Review the result. Ready for `incu-way-prepare-pr`?"** **Stop.**

---

## What NOT to do

- Do not change behavior, add features, or fix bugs found on the way (report them instead).
- Do not touch code outside the branch diff.
- Do not simplify tests to make them pass or delete tests.
- Do not commit, push or open PRs. Use `incu-way-prepare-pr` on the user's explicit request.
- Do not mix cosmetic reformatting of untouched lines into the change.
