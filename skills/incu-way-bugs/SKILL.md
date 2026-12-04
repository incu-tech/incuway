---
name: incu-way-bugs
version: 0.2.0
description: Use for bug, regression, broken behavior, or production issue reports that need expected behavior, reproduction evidence, root cause analysis, or a fix plan before code changes. Trigger when the report is incomplete, high-impact, user-facing, or likely tied to recent changes. Do not trigger for new feature work, security scan remediation, documentation-only requests, or tiny direct fixes where the user explicitly asks to patch now.
---

# Bug Fix Process

A structured, gate-driven workflow for fixing bugs without guessing. Start with discovery and intake, then move through bug documentation, analysis, reproduction, fix planning, implementation, validation, and PR review. The critical gate remains fix plan confirmation: no fix code is written before the user approves the plan.

---

## Repo eligibility check (before anything else)

Before Phase 0, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule, installed always-on)
for the current repo. If it matches, tell the user this repo is blacklisted from incu-way
and ask whether to proceed anyway (a one-off exception) or stop — do not run any phase
until they answer. Missing file, or no match: proceed normally.

---

## Phase 0 — Discovery and Intake

Before touching anything:

1. Read `PRD.md` and relevant docs in `docs/` to understand the affected feature.
2. Check `docs/bugs/` for any related existing reports. If a refined ticket exists for
   this issue at `docs/requirements/{slug}/TICKET.md` (produced by `incu-way-po`), read
   it first and verify — rather than re-derive — its feasibility notes and scope.
3. Clarify the issue intake:
   - what is reported to be broken
   - what should happen instead
   - who is affected
   - environment, severity, and business impact
   - which details are still missing or unverified
4. Discover the codebase context:
   - which feature area or workflow is affected
   - relevant modules, functions, tests, or integrations
   - recent commits or releases that may have introduced the regression
   - any prior bug reports, PRDs, or decisions that define expected behavior
   - other repos in the same product that might share this regression — check the hub
     repo's `CLAUDE.md` for a `repos:` section (wins when present), or fall back to
     `~/.ways/config.yaml`'s `linkedRepos` (format: incu-base's `global-config` rule, installed always-on)
5. Scale discovery to the case:
   - for a small, well-understood bug, keep the pass lightweight
   - for ambiguous, high-severity, or production-facing issues, dig deeper before analysis and fix planning
6. If the bug report is missing critical details, ask focused clarifying questions before moving on.

### Phase 0 exit criteria

Before Phase 1, Claude should be able to state:
- what is broken and what the expected behavior is, as currently understood
- who or what is affected
- which docs, modules, commits, or workflows are likely involved
- what assumptions are currently being made
- what still needs to be confirmed during analysis or with the user

Do not assume expected behavior, root cause, or fix direction just because a bug report sounds plausible. If important details are unclear, surface the uncertainty explicitly.

---

## Isolation setup (immediately after Phase 0)

Before creating any file, ask the user how they want to isolate the work:

> Do you want me to work in a new branch in the current checkout, or create a separate git worktree?

Use the user's answer exactly:
Stop after asking; do not create a branch or worktree until the user chooses one.

If the current checkout has uncommitted changes, stop and ask before switching branches or creating a worktree.

### Option A — Branch in current checkout

```bash
git switch develop
git pull --ff-only
git switch -c fix/{slug}
```

All work — BUG.md, ANALYSIS.md, tests, fix code — happens on this branch in the current checkout. Never write files to `develop` or `main` directly.

### Option B — Separate worktree

Create worktrees only under `.worktrees/`. Do not ask the user for a path.

```bash
git fetch origin develop
mkdir -p .worktrees
git worktree add .worktrees/fix-{slug} -b fix/{slug} origin/develop
```

All work — BUG.md, ANALYSIS.md, tests, fix code — happens exclusively inside this worktree.

---

## State tracking — `.ways/state.json`

Follow the **ways/v1alpha1 state contract** — the canonical `.ways/state.json` format (`schemaVersion` 2), shipped as the **always-on `state-contract` rule** that `ways add` places into the project, so it is already in your context (no path to follow). Its source in this repo, for maintainers, is `ways/rulepacks/state-contract/`. Do not copy or invent a schema in this skill.

Flow-specific values:
- `flow`: `bug`
- `way`: `incu/bugs` · `discipline`: `development` (optionally `wayVersion` from the way manifest)
- Branch pattern: `fix/{slug}`
- Initial `phase`: `discovery`
- `isolationType`: `branch` or `worktree`, from the isolation choice in Phase 0
- Documents: `docs/bugs/{slug}/BUG.md`, `docs/bugs/{slug}/ANALYSIS.md`, `docs/bugs/{slug}/FIX_PLAN.md` (plus `docs/bugs/{slug}/TEST-CASES.md` only when no PRD catalog owns the behavior)
- Gates: `fix-plan`, `pr`

At session start, read `.ways/state.json` if it exists. If its `branch` matches the current `fix/{slug}` branch, report the current phase/next step/pending gates and resume from that state. If it does not exist, or it exists but its `branch` does not match (a stale file inherited from a merged item), start at Phase 0 and create/overwrite it at `.ways/state.json` right after the selected isolation setup. On each transition also update `lastPhase` (the phase you're leaving).

**Update points (phase → what to write):**

| When | `phase` | Documents / gates / steps |
|------|---------|---------------------------|
| BUG.md written | `document` | `BUG.md` → `approved` |
| ANALYSIS.md written | `analysis` | `ANALYSIS.md` → `approved` |
| Reproduction test added (failing) | `reproduction` | — |
| FIX_PLAN.md drafted | `fix-plan` | `FIX_PLAN.md` → `in-review` |
| **Gate passed (fix plan)** | `implementation` | `FIX_PLAN.md` → `approved`; gate `fix-plan` → `passed`; **generate `steps` from the fix plan — one entry per actionable change, all `todo`**, plus one step for the regression case and one per affected catalog |
| During implementation | `implementation` | mark each step `in-progress` → `done` (or `blocked`) — write the state file **per step, immediately**, never batched at the end of the phase |
| Validation | `validation` | — |
| PR fix→develop opened | `pr` | gate `pr` → still `pending`; set its `url` to the PR link |
| PR merged | `done` | gate `pr` → `passed` |

Do not commit `.ways/state.json` yourself — only write it. When the user wants to persist a checkpoint, suggest invoking `incu-way-prepare-pr`, which commits it together with the docs/code of that transition.

---

## Phase 1 — Document the Bug

**Where to save:**

```
docs/bugs/{bug-slug}/BUG.md
```

**Slug format:** `{zero-padded-id}-{kebab-description}`
Examples: `001-import-totals-zero`, `002-contact-dedup-missing`

**Finding the next ID — check every place it could already be taken, not just this
checkout.** A counter that only looks at the current branch collides the moment two bugs
are worked in parallel, two worktrees/branches off the same base each compute the same
"next" number independently, and this has happened in practice (with PRDs; the same
counter shape has the same failure mode here). Scanning alone does not close that: two
agents can both scan at the same instant, both compute the same number, and only then
create their directory. Hold a lock across the scan-and-reserve sequence so that cannot
happen on one machine:

0. Acquire a same-machine lock before scanning anything:
   ```bash
   LOCK="$(git rev-parse --git-common-dir)/incu-way-bug-slug.lock"
   until mkdir "$LOCK" 2>/dev/null; do sleep 0.2; done
   trap 'rmdir "$LOCK"' EXIT
   ```
   `mkdir` succeeds for exactly one process at a time, and `--git-common-dir` resolves to
   the same shared path from every worktree of this repo, so the lock is visible across
   worktrees. A separate lock name from `incu-way-development`/`incu-way-po`, since
   `docs/bugs/` is its own id space, not shared with `docs/prds/`/`docs/requirements/`.
1. List IDs already used in **this** checkout's `docs/bugs/`.
2. List every other worktree of this repo (`git worktree list`) and read **their**
   `docs/bugs/` too, a sibling worktree's bug doc doesn't show up in `git status` here,
   but it's sitting right there on disk.
3. Fetch the default branch (`git fetch origin {default}`) and list what's already merged
   there (`git ls-tree --name-only origin/{default} -- docs/bugs/`), an ID merged by
   someone else since this branch was created won't be in your local tree yet.

Take the ID **one past the highest** found across all three, and **create
`docs/bugs/{id}-{slug}/` immediately, before releasing the lock** (even just an empty
placeholder file reserves it). Only then let the lock go (the `trap` above handles this
automatically, including on failure). That reservation, while the lock is still held, is
what actually closes the same-machine race, not the scan by itself.

### BUG.md structure

```markdown
# Bug — {Short Description}

## Status
Reported | Analyzing | Fix Planned | Fixing | Fixed

## Description
What is happening vs. what should happen.

## Steps to reproduce
1.
2.

## Expected behavior

## Actual behavior

## Context
- Environment: local / staging / production
- Affected commit / version:
- Affected users or records:
- Severity: Low / Medium / High / Critical

## Logs / stack trace
```

---

## Phase 2 — Analysis

**Where to save:**

```
docs/bugs/{bug-slug}/ANALYSIS.md
```

### ANALYSIS.md structure

```markdown
# Analysis — {Bug Description}

## Root cause
What is the actual underlying cause.

## Affected code
Files, functions, or modules involved.

## Impact
How many users/records affected. Any data integrity risk.

## Reproduction path
How to reliably trigger the bug.

## Existing test cases
Search: `testing_tools.py impact` by routes {…} / files {…}.
| Case | Catalog | Expected the wrong behavior? | Current coverage | Note |
|---|---|---|---|---|
Prior evidence (no case or no test): {citations from `testing_tools.py evidence`, or "none"}.
```

Do not treat a suspected root cause as confirmed until the analysis and reproduction evidence support it.

### Existing test cases (when `.ways/testing.yaml` exists)

The project's test catalogs may already describe the broken behavior. Look it up with the shared
script shipped with `incu-way-test-catalog` (`{skills}/incu-way-test-catalog/scripts/testing_tools.py`,
where `{skills}` is the folder that holds this skill; run it from the repo root) — never by hand:

```bash
python3 {skills}/incu-way-test-catalog/scripts/testing_tools.py impact --routes {route} --files {files involved} --grep "{key term}"
python3 {skills}/incu-way-test-catalog/scripts/testing_tools.py evidence --routes {route} --terms "{UI text},{function}"
```

- **A case expected the wrong behavior** (its Gherkin asserts what is now the bug): write it in the
  table — it will be marked `Modificado por bug {slug}` in the fix.
- **A case describes the right behavior but has no test**: note it — the reproduction test will
  carry its ID.
- **No case, or no test:** cite the prior evidence the `evidence` command finds and you confirmed
  (TESTING.md › section, PR #n, bug docs). Never assume something was tested.
- If `.ways/testing.yaml` is missing, write "Testing config missing" in the section and suggest
  `incu-way-init`; do not improvise the search.

---

## Phase 3 — Reproduction Test

Before writing any fix code, write a test that **fails** because of the bug:

1. Write a unit or e2e test that exercises the broken behavior. **If a catalog case already describes
   the right behavior, put its ID at the start of the test name** (`test("REP-PER-015 · …")`); if
   there is no case, the regression case created in Phase 5 will give it one.
2. Run it — it must fail on the current codebase.
3. Suggest invoking `incu-way-prepare-pr` to commit it (`test(fix-{slug}): add reproduction test for {bug description}`) — do not commit it yourself.

```bash
pnpm test  # Must FAIL — confirms the bug is reproduced
```

The reproduction test turning green is the definition of "fixed."

If the bug cannot be reproduced in a test, document why in ANALYSIS.md and surface it to the user before proceeding.

Do not use the reproduction phase to smuggle in a fix. The purpose here is to prove the current behavior is broken.

---

## Phase 4 — Fix Plan

**Where to save:**

```
docs/bugs/{bug-slug}/FIX_PLAN.md
```

### FIX_PLAN.md structure

```markdown
# Fix Plan — {Bug Description}

## Branch / worktree
Branch: fix/{slug}
Isolation mode: current checkout branch | separate worktree

## Root cause (one line)

## Fix approach
What will be changed and why.

## Files affected

## Risks / side effects
Could this fix break anything else?

## Impact on existing test cases
Search includes `testing_tools.py impact --grep` for each shared surface.
| Case | Catalog | Change | Reason | Current coverage | Affected test |
|---|---|---|---|---|---|
| REP-PER-007 | 010 | Modify | Expected the wrong limit | Sin test · sin evidencia | (create) |
Regression case: {catalog that owns the behavior} → new ID `{next-id}` (`Origen: bug {slug}`).
No impact: {catalogs reviewed that do not change} | No prior catalogs.

## Shared surfaces in the diff
Whole diff against the base, not only the files in the fix.
| Surface | Why shared | Other consumers | Catalogs / tests |
|---|---|---|---|
None: the diff stays inside this fix.

## Rollback
How to revert if the fix introduces a regression.
```

**Where the regression case goes.** In the catalog of the PRD that owns the behavior, with a new ID of
that catalog's prefix (`testing_tools.py next-id {PFX}-{AREA}`). If two or more catalogs cover the
behavior, propose one with your reasoning and **ask the person** — it depends on the case. If no
catalog covers the route, a small `docs/bugs/{slug}/TEST-CASES.md` in the bug folder (same format,
its own prefix). The regression case is always born with a test. An affected case without a test gets
its test in this fix, not later.

### Shared surfaces in the diff (mandatory)

The same rule as `incu-way-development`, and the always-on `shared-change` rule. A fix that edits a
migration, a shared component, configuration, a constant, or copy can break a feature that is not the
one under repair. Before the gate:

1. Read the **whole diff** against the base branch. Include migrations, schema, policies,
   configuration, constants, copy, translations, and components — not only the files named in the fix.
2. A path is shared when it matches `shared.globs` in `.ways/testing.yaml`, or when another feature
   imports it or reads that table, column, key, constant, or string.
3. For each shared surface, run `testing_tools.py impact --grep "{name}"` and add the other features'
   cases to the impact table. An affected case without a test gets its test in this fix.
4. If `.ways/testing.yaml` has no `shared` key, still do steps 1–3 and write
   `shared: not configured — classified from the diff`.
5. When nothing is shared, write `None: the diff stays inside this fix.`

### Gate — Fix Plan Confirmation

After writing the fix plan:
- Include the **impact on existing test cases** table, the **shared surfaces** table (or "none"), and where the regression case goes in the gate summary.
- Say: **"Fix plan ready at `docs/bugs/{slug}/FIX_PLAN.md`. Please review before I start coding."**
- **Stop. Do not write any fix code until the user says OK.**

---

## Phase 5 — Implementation

After the user approves the fix plan:

### Rules

- Fix only what's described in the fix plan — no extra cleanup.
- Run `pnpm typecheck && pnpm lint && pnpm test` at each checkpoint, then suggest invoking `incu-way-prepare-pr` to commit — do not commit yourself. If the checkpoint touches a shared surface, `pnpm test` is the full suite: do not pass a path or a name filter. The reproduction test from Phase 3 is the one run that stays filtered, and only to prove that case.
- The reproduction test from Phase 3 must be green after the fix.
- No regressions in existing tests.
- **Close the catalog loop** (when `.ways/testing.yaml` exists), as approved in the fix plan:
  - add the **regression case** to the owning catalog: new ID, `Origen: bug {slug}` in the first
    Gherkin line and in the «Caso» column, coverage pointing at the reproduction test (which carries
    the ID), status `Vigente`; cite any prior manual evidence of the old behavior in the case;
  - mark each case that expected the wrong behavior `Modificado por bug {slug} (dd/mm/aaaa)`, with the
    corrected Gherkin and the old one kept as history (`# Motivo: …`); adjust the tests carrying its ID;
  - update `**Actualizado:**` of each touched catalog and regenerate the index with
    `testing_tools.py index` — never edit it by hand.
  Format: `incu-way-test-catalog` › `references/catalog-format.md`.

### Suggested commit format (for `incu-way-prepare-pr` to use)

```
fix({slug}): {short description}

- Root cause: {one line}
- Tests: {what covers the fix}
```

---

## Phase 6 — Validation

Checklist before opening the PR:

- [ ] Reproduction test from Phase 3 is green
- [ ] All existing tests pass (`pnpm test`, `pnpm test:e2e`)
- [ ] `pnpm typecheck` exits 0
- [ ] `pnpm lint` exits 0
- [ ] `pnpm build` succeeds
- [ ] No regressions in existing tests
- [ ] Whole diff reviewed for shared surfaces; the list (or "none") is in `ANALYSIS.md`
- [ ] For each shared surface, the full `unit` and `e2e` commands ran with no path filter and no name filter (`testing_tools.py commands` when `.ways/testing.yaml` exists; otherwise the repo's full suites). Consumers and the commands that ran are in `ANALYSIS.md`. A filtered run is not green. The reproduction test may still be run alone, and that run is not the validation.
- [ ] BUG.md status updated to `Fixed`
- [ ] Regression case in the owning catalog (or the bug's own `TEST-CASES.md`), its test fails without the fix and passes with it
- [ ] `testing_tools.py check --all` clean and the index regenerated (when `.ways/testing.yaml` exists)
- [ ] Snyk code scan clean (no new issues)
- [ ] Snyk dependency scan clean (no new issues)
- [ ] SonarQube scan clean (no new issues)

When `.ways/testing.yaml` exists, the commands above come from it (`testing_tools.py commands`; run the
regression E2E alone with `commands --role e2e_single --ids "{ID}"`); the repo's Definition of Done
decides what has to pass. A command marked `pendiente` is skipped and reported as not run — never as
green.

### Security scans

Same process as the development skill. Run all three scans against the selected working location. Fix every issue introduced by this fix's commits.

**Snyk SAST:**
```
snyk_code_scan: path=<absolute path to the selected working location>, severity_threshold=low
```

**Snyk SCA:**
```
snyk_sca_scan: path=<absolute path to the selected working location>, severity_threshold=low, all_projects=true
```

**SonarQube:**
```bash
bash run-sonar.sh
```

If `snyk_code_scan`, `snyk_sca_scan`, or `run-sonar.sh` is unavailable, record the missing tool in `docs/bugs/{slug}/ANALYSIS.md`, include the exact command or tool name that failed, and ask the user whether to install/configure it or proceed with the available validation only. Do not report the scan as clean when it did not run.

Fix loop: address issue → `pnpm typecheck && pnpm lint && pnpm test` → suggest `incu-way-prepare-pr` to commit → rescan → repeat until clean.

---

## Phase 7 — PR

After validation passes, suggest invoking `incu-way-prepare-pr` to push `fix/{slug}` and open the PR. Do not push or run `gh pr create` yourself.

**Suggested PR title/body for `incu-way-prepare-pr` to use:**

```
Title: fix({slug}): {short description}
```

**PR body must include:**
- **Bug:** link to `docs/bugs/{slug}/BUG.md`
- **Root cause:** one line
- **Fix:** brief description of what changed and why
- **Tests:** reproduction test name + any other coverage added
- **Checklist:** typecheck ✅ lint ✅ tests ✅ build ✅ snyk-code ✅ snyk-deps ✅ sonarqube ✅

Once opened, share the PR URL with the user. **Stop. Do not merge until user approves.**

---

## File layout per bug

```
docs/bugs/{bug-slug}/
  BUG.md          # Bug report (Phase 1)
  ANALYSIS.md     # Root cause analysis (Phase 2)
  FIX_PLAN.md     # Fix approach + gate (Phase 4)
  TEST-CASES.md   # Only when no PRD catalog owns the behavior (Phase 5)
```

---

## Quick reference — gates

| Gate | Trigger | What to say | Block until |
|------|---------|-------------|-------------|
| 1 | Fix plan written | "Fix plan ready at `docs/bugs/{slug}/FIX_PLAN.md`. Please review." | User says OK |
| 2 | Validation passes | Suggest `incu-way-prepare-pr` for PR fix→develop; share URL once user runs it | User approves PR |

---

## What NOT to do

- Do not write fix code before the user approves the fix plan.
- Do not fix more than what's in the plan — extra improvements belong in a feature branch.
- Do not skip the reproduction test — if you can't reproduce the bug, say so in ANALYSIS.md and ask.
- Do not assume the expected behavior, root cause, or correct fix without evidence from docs, analysis, tests, or user clarification.
- Do not turn an incomplete bug report into a confident fix plan — surface missing details first.
- Do not skip `pnpm typecheck && pnpm lint && pnpm test` before declaring done.
- Do not treat a filtered test run as validation when the diff has a shared surface. Read the whole diff first.
- Never merge directly — always via PR.
- Never touch `develop` or `main` directly — use the isolation mode the user selected.
