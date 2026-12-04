---
name: incu-way-test-cycle
version: 0.2.0
description: Use for the full QA cycle of a screen or feature, as part of the validation phase before Gate 3 of incu-way-development — generates the test-case catalog (incu-way-test-catalog + incu-way-tester agent), verifies bugs, takes the open questions and the tests to create to the person and records the decisions, fixes bugs with a failing test first, automates the prioritized cases as E2E (proving they fail without the fix), regenerates the test index and updates TESTING.md. Trigger on "validate the screen thoroughly", "full QA", "put the feature through testing", "test cases and E2E", "cover the cases end to end", or when closing the validation phase of a feature with UI. If they only want the catalog document, use incu-way-test-catalog. Do not use for an isolated bug (incu-way-bugs) or to review a diff (code-review).
---

# Test cycle of a feature

Takes a screen from "it works" to "it is covered": catalog → decisions → fixes → E2E → documentation.
It fits **Phase 4 (Validation) of `incu-way-development`, before Gate 3**: it runs once the feature is
implemented and before asking the person to test it. `incu-way-development` invokes it when the
feature has UI or the plan asks for it; it can also run standalone.

Rules for the whole cycle:
- **Project specifics come from `.ways/testing.yaml`** (paths, commands, E2E setup, where business
  logic lives). Nothing about a particular repo is written in this skill. Missing file → stop and
  propose `incu-way-init`.
- **The Definition of Done decides what has to pass** (`dod` in the config). The config only says how
  each command runs. If they disagree, the DoD wins and you say so.
- **Mechanical work goes through `testing_tools.py`** (shipped with `incu-way-test-catalog`:
  `{catalog-skill}/scripts/testing_tools.py`, run from the repo root). Resolve every command with
  `testing_tools.py commands --role {role}`: exit 3 = `pendiente` → skip it, say so in the summary and
  **never report it as green**; exit 4 = `no aplica` → skip it and give the recorded reason.
- Requirements are not invented: what is not defined is an open question.
- **No step touches git.** At checkpoints and at the end, suggest `incu-way-prepare-pr`.

---

## Repo eligibility check (before anything else)

Before Phase 1, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule,
installed always-on) for the current repo. If it matches, tell the user this repo is blacklisted from
incu-way and ask whether to proceed anyway (a one-off exception) or stop — do not run any phase until
they answer. Missing file, or no match: proceed normally.

---

## Isolation setup

Inside `incu-way-development` (the normal case) this cycle works in the feature's branch or
worktree — no new isolation. Standalone, when the current branch is `develop` or `main`, ask before
creating any file:

> Do you want me to work in a new branch in the current checkout, or create a separate git worktree?

Use the user's answer exactly:
Stop after asking; do not create a branch or worktree until the user chooses one.

If the current checkout has uncommitted changes, stop and ask before switching branches or creating a worktree.

### Option A — Branch in current checkout

```bash
git switch develop
git pull --ff-only
git switch -c chore/tests-{slug}
```

### Option B — Separate worktree

Create worktrees only under `.worktrees/`. Do not ask the user for a path.

```bash
git fetch origin develop
mkdir -p .worktrees
git worktree add .worktrees/chore-tests-{slug} -b chore/tests-{slug} origin/develop
```

---

## Phase 1 — Catalog

Follow `incu-way-test-catalog` completely (configuration, locate the feature, launch
`incu-way-tester`, verify, present). While the agent runs, tell the person and do not anticipate
results. Then:

1. `check --all` — structure of this catalog **and** the cross-catalog check (unique prefixes, index
   complete and fresh, IDs in test names exist and are not obsolete, cross references).
2. `coverage {catalog}` — the «Tests to create» list: `Manual previa · a formalizar` and `Sin
   evidencia`, ordered by priority.

## Gate A — The person's decisions

Present in one batch (with `AskUserQuestion`, up to 4 questions at a time if needed):
- The **open questions** that change expected values or behavior, with your recommendation.
- The **verified bugs**, with the proposal of what to fix now and what to defer.
- The **tests to create**: High cases without a test are in the top to automate by default; for the
  rest, the person chooses which are automated now. The others stay visible in the index (no
  deadline — each repo decides when to formalize them).

**Stop until they answer.** With the answers:
1. Record each decision in the PRD (decision table or "Open questions", with the date) and in the
   catalog § 5 (`**Respondida (dd/mm):** …`). If a decision changes an FR, update the FR.
2. **Recompute the expected values** of every case the decision affects. Do not trust values the agent
   computed with the previous behavior.
3. If the flow keeps `.ways/state.json` with `steps`, add/update a step for this cycle.

## Phase 2 — Fixes

For each bug to fix and each decision that changes code:
1. **Unit test that fails first** (in `code.business_logic`, `code.contracts` or the screen's module).
2. Fix in the right layer (`code.business_logic` for rules and authorization; the UI only displays).
3. Run `verify` (via `commands --role verify`). If `mutation` is `ok`, add the new files to its scope.
4. Mark the bug in the catalog § 6 as `**Corregido (dd/mm):** …` and correct any stale documentation
   the agent pointed at.

## Phase 3 — E2E of the prioritized cases

Read the project's playbook (`docs.playbook`) before starting: it has the E2E infrastructure and the
locator mistakes the repo already paid for. `references/e2e-principles.md` has the rules that hold in
any repo.
1. **Data:** extend the fixtures (`e2e.fixtures`) with what the catalog § 4 asks for the chosen cases.
   Recompute by hand the values that change when data is added (orders, totals) and update the
   existing assertions affected.
2. **Spec:** `e2e.spec_pattern` (e.g. `{e2e.dir}/{feature}-casos.spec.ts`), one test per case (or per
   `Ejemplos:` row), with the **catalog ID at the start of the test name**. Translate the Gherkin as
   is: *Given* = data and login, *When* = navigation, *Then* = assertions.
3. Run the **whole** E2E suite (`commands --role e2e`, including its `before:` step), not only the new
   tests: new data can break old assertions.
4. **Real regression:** for each fixed bug, disable the fix, run only its tests
   (`commands --role e2e_single --ids "ID|ID"`), confirm they fail, and restore. If they pass without
   the fix, the test protects nothing: rewrite it.
5. Update the catalog: the automated cases move to `{file} › {test name}` coverage; `Manual previa`
   cases that got a test lose the «a formalizar» note.
6. Evidence: screenshots per role of new or fixed states in `docs.evidence` (git-ignored).

If `e2e` or `e2e_single` is `pendiente`, skip this phase, say so, and leave the cases in «Tests to
create» — do not report E2E as done.

## Phase 4 — Close

0. Read the **whole branch diff** against the base. If it contains a shared surface — a path in
   `shared.globs`, or a migration, component, config key, constant, or string that another feature
   uses — name the other consumers (`impact --grep` on that name) in the summary. `verify` and `e2e`
   below are the unfiltered commands. A path filter or a name filter is not green. No shared surface:
   say "none".
1. Run what the DoD requires through the config: `verify`, `e2e`, and `mutation` if `ok`. A step that
   did not run is reported as not run — never as clean.
2. Catalog § 8: table of what was automated (`Caso | Test`) with the date; update `**Actualizado:**`.
3. `index`, then `check --all` — clean.
4. `TESTING.md` (the feature's testing guide): validation numbers, the catalog section, and the manual
   scenarios that changed with the decisions.
5. Summarize for the person: decisions recorded, bugs fixed (with their regression test), cases
   automated, validation numbers, commands skipped as `pendiente`, what remains (unanswered questions,
   deferred bugs, tests still to create).
6. Suggest `incu-way-prepare-pr` to commit. Propose two commits: fixes and decisions (`fix(...)`) on
   one side, catalog, index and E2E (`test(...)`) on the other.

## Gate B

The person reviews the summary and decides whether to commit, to continue with more cases from the
catalog, or to return to Gate 3 of `incu-way-development` to test the feature.
**Stop. Do not proceed until the user says OK.**
