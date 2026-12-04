---
name: incu-way-test-catalog
version: 0.2.0
description: Use to write or update the exhaustive test-case catalog (TEST-CASES.md) of a screen or feature — happy paths, errors, edges and extremes in Gherkin, with calculated expected values, current coverage with cited prior evidence, test data, open questions and possible bugs — by launching the incu-way-tester agent and verifying what it returns. Trigger on "test cases", "what should we test", "QA review", "test catalog", "Gherkin scenarios", "edge cases" for a screen, even when the skill is not named. If they also want decisions, fixes and E2E automation, use incu-way-test-cycle. Do not use to write a single test or to review a diff (use code-review).
---

# Test-case catalog

Produces `{docs.prds}/TEST-CASES.md` (or `{docs.bugs}/TEST-CASES.md`): the catalog of test cases of
one screen or feature, the base for its E2E and unit tests. The heavy lifting is done by the
**incu-way-tester** agent (bundled with this skill at `agent/incu-way-tester.md`); this skill prepares
the brief, launches it, verifies what comes back and presents it to the person.

This skill **only documents**: it does not fix code, does not write tests and never touches git. The
full cycle (decisions, fixes, E2E) is `incu-way-test-cycle`, which uses this skill as its first step.

**Everything project-specific comes from `.ways/testing.yaml`** (paths, commands, E2E setup, where
logic lives, catalog language). **Everything mechanical is done by `scripts/testing_tools.py`**
(`{skill}` below is the directory of this SKILL.md; run the script from the repo root). If a
subcommand exists for something, use it; if it fails or does not cover a case, say so and note what
you did by hand.

| Need | Command |
|---|---|
| Validate a catalog / everything | `python3 {skill}/scripts/testing_tools.py check {catalog}` · `check --all` |
| Regenerate the global index | `python3 {skill}/scripts/testing_tools.py index` |
| Cases touched by routes / FRs / files | `python3 {skill}/scripts/testing_tools.py impact --routes … --frs PFX:1,2 --files …` |
| Prior evidence for a case without a test | `python3 {skill}/scripts/testing_tools.py evidence --case ID` |
| Coverage and tests to create | `python3 {skill}/scripts/testing_tools.py coverage {catalog}` |
| Next free ID, prefix check | `python3 {skill}/scripts/testing_tools.py next-id PFX-AREA` |
| How to run a command role | `python3 {skill}/scripts/testing_tools.py commands [--role e2e_single --ids "A|B"]` |

---

## Repo eligibility check (before anything else)

Before Step 0, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule,
installed always-on) for the current repo. If it matches, tell the user this repo is blacklisted from
incu-way and ask whether to proceed anyway (a one-off exception) or stop — do not run any step until
they answer. Missing file, or no match: proceed normally.

---

## Step 0 — Configuration

1. Read `.ways/testing.yaml`. **If it is missing, stop** and propose running `incu-way-init` (which
   creates it from `templates/testing.template.yaml` and asks how to fill it). Do not guess paths or
   commands.
2. Read the Definition of Done the config points at (`dod`). If the config and the DoD disagree, the
   DoD wins — say so.
3. If a value this run needs is missing or still `[TODO: …]` (for example `e2e.fixtures`), ask the
   person now, role by role, and record the answer in `.ways/testing.yaml`. Do not assume.

## Isolation setup

When this skill runs **inside another flow** (`incu-way-development`, `incu-way-bugs`,
`incu-way-test-cycle`), it writes into that flow's branch or worktree — no new isolation. When it runs
**standalone** and the current branch is `develop` or `main`, ask before creating any file:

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

## Step 1 — Locate the feature

1. Read `.ways/state.json` if it exists and its `branch` matches the current branch: `slug` and the
   PRD/bug folder come from there. Otherwise ask for the feature or derive it from the branch
   (`feat/{slug}`, `fix/{slug}`).
2. Confirm the PRD exists under `docs.prds` (or the bug folder under `docs.bugs`). Without a PRD the
   agent has nothing to compare against: say so and ask whether to continue (it will raise more open
   questions).
3. Locate the screen's route and code (`code.screens`, `code.business_logic`, `code.contracts`) with a
   couple of searches. Do not read it all — the agent does that.
4. Run `impact --routes {routes}` to see which existing catalogs already cover these routes. They are
   the agent's context (and, if the feature changes their behavior, the plan's impact section). A
   shared surface that does not share the route (a migration, a component, a config key, a constant,
   copy) is classified by the calling flow from the whole diff; it reaches those catalogs through
   `impact --grep "{name}"`.
5. Choose the **ID prefix** (2–5 letters, e.g. `REP` for Reports) and confirm it is free with
   `next-id {PFX}-ACC` (it fails if another catalog owns the prefix).
6. If a `TEST-CASES.md` already exists in the folder, the agent **updates** it (keeps IDs, § 5
   decisions and § 6 fixes); it never overwrites it.

## Step 2 — Launch the agent

Launch it in the background with `subagent_type: "incu-way-tester"`. If that type is not available
in the session (the agent file is not installed in `.claude/agents/`, or was added after the session
started), use `subagent_type: "general-purpose"` with `model: "opus"` and start the prompt with:
«Your full instructions are in `{skill}/agent/incu-way-tester.md` (ignore the frontmatter). Read it
first and follow it exactly», followed by the brief. That file ships with this skill, so the fallback
always finds it.

The brief is short because the instructions live in the agent; what changes per feature is this:

```
Feature: {title} ({ticket}). PRD: {prd path}. Routes: {routes}.
Main code: {screens, core logic, contracts, queries}.
ID prefix: {PFX}. Output: {folder}/TEST-CASES.md {(create) | (update: keep IDs and § 5/§ 6)}.
Branch: {branch}. Config: .ways/testing.yaml. Format: {skill}/references/catalog-format.md.
Script: {skill}/scripts/testing_tools.py. Related catalogs (impact): {list or "none"}.
Extra focus (optional): {what the person asked to prioritize}.
```

Tell the person the agent is running and usually takes 15–30 minutes. Do not invent results meanwhile.

## Step 3 — Verify what it returned

The agent writes confidently even when wrong. Before presenting:

1. **Structure:** `check {catalog}`. Fix mechanical issues by hand (duplicated IDs, index row without
   scenario) or ask the agent to fix them. Compare the counts with the document's own summary.
2. **High-severity bugs:** reproduce each one before reporting it (`commands --role script` for an
   isolated snippet, an existing test, or reading the full path). If it does not reproduce, lower its
   confidence in § 6.
3. **Calculated values of High cases:** recheck two or three by hand (an order, a total). If a product
   decision changes a value, it must be recomputed in every case that uses it.
4. **Coverage:** pick two cases marked as covered and confirm the cited test exists and carries the
   ID. Pick two or three `Manual previa` cases and confirm the source really says what the catalog
   claims; if not, downgrade them to `Sin test · sin evidencia`.
5. **Index:** `index`, then `check --all`. Every catalog edit ends with the index regenerated — never
   edit `docs.index` by hand.

## Step 4 — Present

Summarize in the reply, without pasting the document:
- Catalog path and total cases by type and priority; coverage (with test, partial, to formalize, no
  evidence) from `coverage`.
- Bugs in a table (ID, severity, what happens), marking which ones you verified.
- Open questions that block expected values, for the person to decide.
- «Tests to create» (to formalize / no evidence) and the top cases to automate first.
- Suggested next step: `incu-way-test-cycle` to decide, fix and automate.

## Notes
- **Format:** `references/catalog-format.md` (sections, nine index columns, status, the four coverage
  values, Gherkin, history, questions and bugs).
- The catalog lives in the PRD/bug folder and ships with the feature. When the person wants to persist
  it, suggest invoking `incu-way-prepare-pr` (catalog + regenerated index in the same commit). Never
  run `git add`, `git commit`, `git push` or `gh pr create` from this skill.
- Cost: a large run is around 300k tokens. For a small screen or an update, narrow the focus in the
  brief.
