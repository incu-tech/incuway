---
name: incu-way-development
version: 0.2.0
description: Use for product feature work that explicitly needs discovery, a PRD, gated implementation planning, or stakeholder approval before code changes. Trigger for ambiguous, cross-cutting, client-requested, or high-risk functionality changes. Do not trigger for small direct code edits, routine refactors, bug fixes, security scans, documentation-only work, or questions about existing code.
---

# Development Process

A structured, gate-driven workflow for shipping new features without guessing. Start with discovery and intake, then move through PRD, planning, implementation, validation, and PRs with explicit user approval at each critical gate.

---

## Repo eligibility check (before anything else)

Before Phase 0, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule, installed always-on)
for the current repo. If it matches, tell the user this repo is blacklisted from incu-way
and ask whether to proceed anyway (a one-off exception) or stop — do not run any phase
until they answer. Missing file, or no match: proceed normally.

---

## Phase 0 — Discovery and Intake (before anything)

Before writing a single line of code or project docs, gather enough product and codebase context to avoid drafting the wrong PRD.

### Discovery checklist

1. Read `PRD.md` (project root).
2. Read all existing docs in `docs/` and all PRDs in `docs/prds/`.
   If a refined ticket exists for this request at `docs/requirements/{slug}/TICKET.md`
   (produced by `incu-way-po`), read it first: treat its acceptance criteria as the
   PRD's starting functional requirements, and verify — rather than re-derive — its
   feasibility notes and affected-module map.
3. Clarify the request in product terms:
   - what change is being requested
   - who it is for
   - what the client or stakeholder is expecting
   - what success looks like
   - what constraints or non-goals already exist
4. Discover the codebase context:
   - current behavior related to the request
   - likely affected modules, entry points, integrations, and tests
   - existing patterns that should be preserved
   - conflicts, overlaps, or dependencies with existing functionality
   - other repos in the same product that might be affected — check the hub repo's
     `CLAUDE.md` for a `repos:` section (wins when present), or fall back to
     `~/.ways/config.yaml`'s `linkedRepos` (format: incu-base's `global-config` rule, installed always-on); neither
     listing this repo just means it's a single-repo product
5. Scale the depth of discovery to the request:
   - for small, well-specified changes, keep the pass lightweight
   - for ambiguous, cross-cutting, or client-sensitive requests, dig deeper before drafting anything
6. If critical unknowns remain, ask focused clarifying questions before moving on to the PRD.

### Phase 0 exit criteria

Before Phase 1, Claude should be able to state:
- the problem being solved and the requested change
- who the change is for and what the client/stakeholder expects
- the success criteria or definition of done known so far
- which docs, modules, flows, or integrations are likely affected
- which assumptions are being made
- which open questions still need user input

If Claude cannot answer those points with reasonable confidence, do not draft the PRD yet. Ask clarifying questions first.

---

## Isolation setup (immediately after Phase 0)

**Before writing any file**, ask the user how they want to isolate the work:

> Do you want me to work in a new branch in the current checkout, or create a separate git worktree?

Use the user's answer exactly:
Stop after asking; do not create a branch or worktree until the user chooses one.

If the current checkout has uncommitted changes, stop and ask before switching branches or creating a worktree.

### Option A — Branch in current checkout

```bash
# Run from the repo root
git switch develop
git pull --ff-only
git switch -c feat/{slug}
```

All subsequent work — PRD, plan, code, docs, commits — happens on this branch in the current checkout. Never write files to `develop` or `main` directly.

### Option B — Separate worktree

Create worktrees only under `.worktrees/`. Do not ask the user for a path.

```bash
# Run from the repo root
git fetch origin develop
mkdir -p .worktrees
git worktree add .worktrees/{slug} -b feat/{slug} origin/develop
```

All subsequent work — PRD, plan, code, docs, commits — happens exclusively inside this worktree. Never write files to `develop` or `main` directly.

---

## State tracking — `.ways/state.json`

Follow the **ways/v1alpha1 state contract** — the canonical `.ways/state.json` format (`schemaVersion` 2), shipped as the **always-on `state-contract` rule** that `ways add` places into the project, so it is already in your context (no path to follow). Its source in this repo, for maintainers, is `ways/rulepacks/state-contract/`. Do not copy or invent a schema in this skill.

Flow-specific values:
- `flow`: `feature`
- `way`: `incu/dev` · `discipline`: `development` (optionally `wayVersion` from the way manifest)
- Branch pattern: `feat/{slug}`
- Initial `phase`: `discovery`
- `isolationType`: `branch` or `worktree`, from the isolation choice in Phase 0
- Documents: `docs/prds/{slug}/PRD.md`, `docs/prds/{slug}/PLAN.md`, `docs/prds/{slug}/TESTING.md` (plus `docs/prds/{slug}/TEST-CASES.md` when the test cycle runs)
- Gates: `prd`, `plan`, `testing`, `pr-develop`, `pr-main`

At session start, read `.ways/state.json` if it exists. If its `branch` matches the current `feat/{slug}` branch, report the current phase/next step/pending gates and resume from that state. If it does not exist, or it exists but its `branch` does not match (a stale file inherited from a merged feature), start at Phase 0 and create/overwrite it at `.ways/state.json` right after the selected isolation setup. On each transition also update `lastPhase` (the phase you're leaving).

**Update points (phase → what to write):**

| When | `phase` | Documents / gates / steps |
|------|---------|---------------------------|
| PRD drafted | `prd` | `PRD.md` → `in-review` |
| **Gate 1 passed** | `plan` | `PRD.md` → `approved`; gate `prd` → `passed` |
| Plan drafted | `plan` | `PLAN.md` → `in-review` |
| **Gate 2 passed** | `implementation` | `PLAN.md` → `approved`; gate `plan` → `passed`; **generate `steps` from the PLAN.md tasks — one entry per actionable task, all `todo`**, plus one step per catalog listed in the plan's impact section (e.g. `T-MET`) |
| During implementation | `implementation` | mark each step `in-progress` → `done` (or `blocked`) — write the state file **per step, immediately**, never batched at the end of the phase |
| Validation | `validation` | `TESTING.md` → `approved` once written |
| **Gate 3 passed** | `review` | gate `testing` → `passed` |
| PR feat→develop opened | `pr-develop` | gate `pr-develop` → still `pending`; set its `url` to the PR link |
| PR merged to develop | `pr-develop` | gate `pr-develop` → `passed` |
| PR develop→main opened | `pr-main` | gate `pr-main` → still `pending`; set its `url` to the PR link |
| PR merged to main | `done` | gate `pr-main` → `passed` |

The `steps` array generated at Gate 2 is what the board shows as progress (e.g. `3/7`). Step ids can mirror the plan's phase labels (`A1`, `A2`, `B1`, …).

Do not commit `.ways/state.json` yourself — only write it. When the user wants to persist a checkpoint, suggest invoking `incu-way-prepare-pr`, which commits it together with the docs/code of that transition.

---

## Phase 1 — Draft PRD

**Goal:** Produce a focused PRD for the new feature based on the discovery work from Phase 0.

### Where to save

```
docs/prds/{prd-slug}/PRD.md
```

**Slug format:** `{zero-padded-id}-{kebab-feature-name}`
Example: `003-contact-export`, `007-auto-tagging-rules`

**Finding the next ID — check every place it could already be taken, not just this
checkout.** A counter that only looks at the current branch collides the moment two
features are worked in parallel, two worktrees/branches off the same base each compute
the same "next" number independently, and this has happened in practice. Scanning alone
does not close that: two agents can both scan at the same instant, both compute the same
number, and only then create their directory. Hold a lock across the scan-and-reserve
sequence so that cannot happen on one machine:

0. Acquire a same-machine lock before scanning anything:
   ```bash
   LOCK="$(git rev-parse --git-common-dir)/incu-way-prd-slug.lock"
   until mkdir "$LOCK" 2>/dev/null; do sleep 0.2; done
   trap 'rmdir "$LOCK"' EXIT
   ```
   `mkdir` succeeds for exactly one process at a time, and `--git-common-dir` resolves to
   the same shared path from every worktree of this repo (not just this checkout), so the
   lock is visible across worktrees, which is exactly where this race happens in practice.
   This is shared with `incu-way-po` (`incu-way-prd-slug.lock`, same id space:
   `docs/prds/` + `docs/requirements/`), not with `incu-way-bugs` (a separate id space).
1. List IDs already used in **this** checkout's `docs/prds/` and `docs/requirements/`.
2. List every other worktree of this repo (`git worktree list`) and read **their**
   `docs/prds/` and `docs/requirements/` too, a sibling worktree's PRD doesn't show up in
   `git status` here, but it's sitting right there on disk.
3. Fetch the default branch (`git fetch origin {default}`) and list what's already merged
   there (`git ls-tree --name-only origin/{default} -- docs/prds/ docs/requirements/`), an
   ID merged by someone else since this branch was created won't be in your local tree yet.

Take the ID **one past the highest** found across all three, and **create
`docs/prds/{id}-{slug}/` immediately, before releasing the lock** (even just an empty
placeholder file is enough to reserve it). Only then let the lock go (the `trap` above
does this automatically, including if a step above fails). That reservation, while the
lock is still held, is what actually closes the same-machine race, not the scan by
itself: a second agent's own step 1 can only start once the lock is free, and by then this
id is already on disk. It still cannot close a true two-different-machines,
never-fetched race, which is an inherent limit of a client-side counter with no central
registry.

If this feature comes from an `incu-way-po` ticket, reuse the ticket's slug
so `docs/requirements/{slug}/` and `docs/prds/{slug}/` line up.

### PRD structure

```markdown
# PRD — {Feature Name}

## Status
Draft | In Review | Approved | In Progress | Done

## Problem
One paragraph. What pain does this solve? Who feels it?

## Goals
Bulleted list. Measurable outcomes where possible.

## Non-goals
What is explicitly out of scope.

## User stories
- As a [role], I want [action] so that [benefit].

## Functional requirements
Numbered list. Concrete, testable.

## Non-functional requirements
Performance, security, accessibility constraints.

## Data model changes
Tables, columns, or relations added/modified. Reference `docs/database-schema.md`.

## UI/UX notes
Key screens or flows. Link wireframes if any.

## Open questions
Unresolved decisions that need user input before implementation.

## Conflicts / dependencies
List any conflicts with existing PRDs or features found in Phase 0.
```

### Gate 1 — PRD review

After writing the PRD:
- Make sure unresolved assumptions and open questions are explicit instead of guessed.
- Surface any open questions explicitly.
- Say: **"PRD draft ready at `docs/prds/{slug}/PRD.md`. Please review before I continue."**
- **Stop. Do not proceed until the user says OK.**

---

## Phase 2 — Implementation Plan

**Goal:** Produce a step-by-step plan that maps PRD requirements to code changes.

### Where to save

```
docs/prds/{prd-slug}/PLAN.md
```

### Plan structure

```markdown
# Implementation Plan — {Feature Name}

## Branch / worktree
Branch name: `feat/{slug}`
Isolation mode: current checkout branch | separate worktree

## Phases

### Phase A — {name}
- [ ] Task 1 (file/module affected)
- [ ] Task 2

### Phase B — {name}
...

## Test plan
- Unit tests: what to cover
- E2E tests: critical paths
- Manual validation checklist
- Test cycle: yes (feature has UI / risky rules) | no (why)

## Impact on existing test cases
Search: `testing_tools.py impact` by routes {…}, files {…}, FR {…}, and `--grep` for each shared surface.
| Case | Catalog | Change | Reason | Current coverage | Affected test |
|---|---|---|---|---|---|
| REP-PER-007 | 010 | Modify | FR 3 widens the range | e2e/reportes-casos.spec.ts › REP-PER-007 | e2e/reportes-casos.spec.ts › REP-PER-007 |
No impact: {catalogs reviewed that do not change}.

## Shared surfaces in the diff
Whole diff against the base, not only this feature's folder.
| Surface | Why shared | Other consumers | Catalogs / tests |
|---|---|---|---|
None: the diff stays inside this feature.

## Rollback notes
How to revert if something goes wrong.
```

### Impact on existing test cases (mandatory section)

A new feature often changes behavior that an earlier PRD already catalogued. Decide it here, in the
plan, so the person approves it at Gate 2 — not by accident during implementation.

1. If `.ways/testing.yaml` exists, run the shared script shipped with `incu-way-test-catalog`
   (`{skills}/incu-way-test-catalog/scripts/testing_tools.py`, where `{skills}` is the folder that
   holds this skill; run it from the repo root):
   ```bash
   python3 {skills}/incu-way-test-catalog/scripts/testing_tools.py impact --routes {routes touched} --files {files touched}
   ```
   Narrow a large result with `--areas`, `--grep` or `--frs PFX:{numbers}` (FR numbers of **that**
   catalog's PRD). Do not search the catalogs by hand.
2. For each case returned, decide with the PRD in hand: **Modify** (the expected behavior changes),
   **Obsolete** (it no longer applies; say which case replaces it, if any) or leave it out (unchanged).
   Copy its «Current coverage» into the table.
3. **An affected case without a test** (`Manual previa · a formalizar` or `Sin test · sin evidencia`)
   adds a plan task to create that test in this implementation — it is not deferred, because this
   change touches it.
4. When nothing matches, write `No prior catalogs` (or the catalogs reviewed under "No impact").
5. If `.ways/testing.yaml` does not exist, write `Testing config missing — impact not computed` in the
   section and suggest running `incu-way-init` to create it; do not improvise the search.

### Shared surfaces in the diff (mandatory)

Searching impact by this feature's routes and files misses a migration, a shared component, a config
key, a constant, or a translation that other features already use. A component that looks right on
the new screen can break an older one. Do this in the same plan, before Gate 2. The always-on
`shared-change` rule states the same obligation for work that does not go through this skill.

1. Read the **whole diff** against the base branch (`git diff origin/develop...`, or the repo's
   default). Include migrations, schema, policies, configuration, constants, copy, translations, and
   components — not only the feature folder.
2. A path is shared when it matches `shared.globs` in `.ways/testing.yaml`, or when a search shows
   another feature imports it or reads that table, column, key, constant, or string. A file only this
   feature uses is not shared.
3. For each shared surface, run `testing_tools.py impact --grep "{name}"` (the table, component, key,
   or string) and add every other feature's case to the impact table, even when its route was not
   edited. Decide Modify, Obsolete, or leave it out, the same way as above.
4. If `.ways/testing.yaml` has no `shared` key, still do steps 1–3 and write
   `shared: not configured — classified from the diff`.
5. When nothing is shared, write `None: the diff stays inside this feature.`

### Gate 2 — Plan review

After writing the plan:
- Do not treat unstated assumptions as approved requirements. If key acceptance criteria are still ambiguous, fix the PRD first.
- Include the **impact on existing test cases** table and the **shared surfaces** table (or "none") in the gate summary: the person approves them together with the plan.
- Say: **"Implementation plan ready at `docs/prds/{slug}/PLAN.md`. Please review before I start coding."**
- **Stop. Do not proceed until the user says OK.**

---

## Phase 3 — Implementation

**Goal:** Implement the feature in the isolated branch or worktree selected by the user.

### Setup

Continue in the isolation mode selected before Phase 1. Do not create a second branch or worktree unless the user asks to change modes.

### Rules during implementation

- Follow CLAUDE.md conventions strictly (naming, server-first, no `any`, etc.).
- Work in logical checkpoints (schema, API, UI, tests). At each checkpoint, run `pnpm typecheck && pnpm lint && pnpm test`, then tell the user the checkpoint is ready and suggest invoking `incu-way-prepare-pr` to commit it — do not run `git add`/`git commit` yourself. If the checkpoint touches a shared surface, `pnpm test` is the full suite: do not pass a path or a name filter.
- All PRD functional requirements must map to at least one test.
- **Update the affected catalogs** (one step per catalog). For each row approved in the plan's impact
  section, in the old catalog: set the status (`Modificado por {ticket} (dd/mm/aaaa)` or `Obsoleto por
  {ticket} (dd/mm/aaaa)` + `Reemplazado por {ID}` when it applies), write the new Gherkin and keep the
  old one below as history with `# Motivo: …` (format: `incu-way-test-catalog`
  `references/catalog-format.md`), update `**Actualizado:**`, and adjust the tests that carry that ID
  (an obsolete ID cannot keep an active test). If the affected case had no test, create it here. Then
  regenerate the index with `testing_tools.py index` — never edit it by hand.

### Suggested commit message format (for `incu-way-prepare-pr` to use)

```
feat({slug}): {short description}

- Requirement FR-N implemented
- Tests added: {what}
```

---

## Phase 4 — Validation

**Goal:** Verify implementation against PRD before handing off to the user.

### Checklist (run before asking user to test)

- [ ] Every functional requirement from the PRD has been implemented.
- [ ] Every item in the test plan is green (`pnpm test`, `pnpm test:e2e`).
- [ ] `pnpm typecheck` exits 0.
- [ ] `pnpm lint` exits 0.
- [ ] `pnpm build` succeeds.
- [ ] No regressions in existing tests.
- [ ] Whole diff reviewed for shared surfaces; the list (or "none") is in `TESTING.md`.
- [ ] For each shared surface, the full `unit` and `e2e` commands ran with no path filter and no name filter (`testing_tools.py commands` when `.ways/testing.yaml` exists; otherwise the repo's full suites). Consumers and the commands that ran are in `TESTING.md`. A filtered run is not green.
- [ ] Open questions from the PRD are resolved (or documented as deferred).
- [ ] PRD status updated to `In Progress → Done` (or `Ready for Review`).
- [ ] Snyk code scan clean (no new issues).
- [ ] Snyk dependency scan clean (no new issues).
- [ ] SonarQube scan clean (no new issues).
- [ ] Test catalogs: `testing_tools.py check --all` clean and the index regenerated (when `.ways/testing.yaml` exists).
- [ ] Test cycle run (`incu-way-test-cycle`) when the feature has UI or the plan asks for it — or the reason it was skipped written in TESTING.md.

When `.ways/testing.yaml` exists, the commands above come from it (`testing_tools.py commands`); the
repo's Definition of Done decides what has to pass. A command marked `pendiente` is skipped and
reported as not run — never as green.

### Test cycle (before Gate 3)

When the feature has UI, or the plan's test plan says so, invoke **`incu-way-test-cycle`** now: it
writes this PRD's `TEST-CASES.md` (through `incu-way-test-catalog` and the `incu-way-tester` agent),
takes the open questions, bugs and tests to create to the person (its Gate A), fixes with a failing
test first, automates the prioritized cases as E2E, regenerates the index and updates `TESTING.md`.
It works in this feature's branch/worktree and touches no git. If the person declines, record why in
`TESTING.md`.

### Security scan (mandatory before Gate 3)

Run all three scans against the selected working location. Fix every issue **introduced by this feature's commits** — pre-existing issues in `main`/`develop` are out of scope unless the fix is trivial. Re-scan after each fix cycle until clean.

**Snyk — source code (SAST):**
Use the `snyk_code_scan` MCP tool:
```
path: <absolute path to the selected working location>
severity_threshold: low
```

**Snyk — dependencies (SCA):**
Use the `snyk_sca_scan` MCP tool:
```
path: <absolute path to the selected working location>
severity_threshold: low
all_projects: true
```
If the folder is not yet trusted, call `snyk_trust` first with the same path.

**SonarQube:**
```bash
bash run-sonar.sh
```
Review the output for issues tagged to files modified in this feature branch. Fix any `BLOCKER` or `CRITICAL` severity issues introduced by new code.

If `snyk_trust`, `snyk_code_scan`, `snyk_sca_scan`, or `run-sonar.sh` is unavailable, record the missing tool in `docs/prds/{slug}/TESTING.md`, include the exact command or tool name that failed, and ask the user whether to install/configure it or proceed with the available validation only. Do not report the scan as clean when it did not run.

**Fix loop:**
1. Address every new issue flagged (upgrade vulnerable dependency, sanitize input, etc.).
2. Run `pnpm typecheck && pnpm lint && pnpm test` to confirm nothing broke.
3. Suggest invoking `incu-way-prepare-pr` to commit the fix (`fix({slug}): address snyk/sonar findings`) — do not commit it yourself.
4. Re-run all three scans.
5. Repeat until all three scans report zero new issues.

### Gate 3 — User testing

After validation passes:
- Write a short **testing guide** at `docs/prds/{slug}/TESTING.md`:
  - How to start the feature (URL, CLI command, etc.)
  - Step-by-step scenarios to exercise (happy path + edge cases)
  - Known limitations or deferred items
- Say: **"Implementation complete and validated. Testing guide at `docs/prds/{slug}/TESTING.md`. Please test and let me know."**
- **Stop. Wait for user feedback.**

---

## Phase 5 — Merge via Pull Requests

**Goal:** Integrate the feature into `develop` and then `main` through reviewed PRs. Never merge branches directly — always use PRs.

### Branch flow

```
feat/{slug}  →  develop  →  main
               (PR 1)      (PR 2)
```

### PR 1 — feat/{slug} → develop

After the user validates (Gate 3 passed), tell the user the branch is ready and suggest invoking `incu-way-prepare-pr` to push `feat/{slug}` and open the PR to `develop`. Do not push or run `gh pr create` yourself — `incu-way-prepare-pr` is the only skill that does that, and only when the user asks it to.

**Suggested PR title/body for `incu-way-prepare-pr` to use:**

```
Title: feat({slug}): {short feature name}
```

**PR body must include:**
- **Summary:** 2-4 bullets describing what was built and why.
- **PRD:** link to `docs/prds/{slug}/PRD.md`.
- **Testing:** link to `docs/prds/{slug}/TESTING.md`.
- **Checklist:** typecheck ✅, lint ✅, tests ✅, build ✅, snyk-code ✅, snyk-deps ✅, sonarqube ✅, user validated ✅.

Once opened, share the PR URL with the user. **Stop. Do not merge until the user approves the PR.**

### PR 2 — develop → main

After PR 1 is merged to `develop`, suggest invoking `incu-way-prepare-pr` again to open the PR from `develop` → `main`.

**Suggested PR title/body for `incu-way-prepare-pr` to use:**

```
Title: release: {slug} — {short feature name}
```

**PR body must include:**
- What features/fixes are included in this release.
- Link to the develop → feat PR for full diff context.

Once opened, share the PR URL with the user. **Stop. Do not merge until the user approves.**

---

## Quick reference — gates

| Gate | Trigger | What to say | Block until |
|------|---------|-------------|-------------|
| 1 | PRD written | "PRD draft ready at `docs/prds/{slug}/PRD.md`. Please review." | User says OK |
| 2 | Plan written (with the impact on existing test cases and the shared surfaces in the diff) | "Implementation plan ready at `docs/prds/{slug}/PLAN.md`. Please review." | User says OK |
| 3 | Security scans clean + validation passes | "Implementation complete. Testing guide at `docs/prds/{slug}/TESTING.md`. Please test." | User feedback |
| 4 | User validated | Suggest `incu-way-prepare-pr` for PR feat→develop; share URL once user runs it | User approves PR |
| 5 | PR 1 merged | Suggest `incu-way-prepare-pr` for PR develop→main; share URL once user runs it | User approves PR |

---

## File layout per feature

```
docs/prds/{prd-slug}/
  PRD.md        # Feature spec (Phase 1)
  PLAN.md       # Implementation plan (Phase 2)
  TESTING.md    # Testing guide (Phase 4)
  TEST-CASES.md # Test-case catalog (Phase 4, incu-way-test-cycle — when it runs)
docs/testing/
  INDEX.md      # Global test-case index (generated by testing_tools.py index)
```

---

## What NOT to do

- Do not write code before Gate 1 is cleared.
- Do not start implementation before Gate 2 is cleared.
- Do not merge to `main` without user sign-off after Gate 3.
- **Never merge branches directly** — always via PR, regardless of how small the change.
- Do not invent client requirements, implied scope, or acceptance criteria during discovery, PRD drafting, or planning.
- Do not draft the PRD if the request is still ambiguous enough that client expectations, constraints, or likely affected areas are unclear.
- Do not invent requirements not in the PRD — if something is unclear, add it to Open Questions and surface it at Gate 1.
- Do not skip `pnpm typecheck && pnpm lint && pnpm test` before declaring implementation done.
- Do not treat a filtered test run as validation when the diff has a shared surface. Read the whole diff first.
