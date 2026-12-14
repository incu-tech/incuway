---
name: incu-way-db-review
version: 0.1.3
description: Use to review database code in the current branch or a named module - queries, schema changes, migrations, indexes, transactions and access control. Checks for unindexed filters and joins, N+1 patterns, wrong data types (money, time, ids), missing constraints and foreign-key indexes, unsafe migrations, long transactions around external calls, lock ordering, unparameterized SQL, and over-broad grants. Reports findings by severity with a concrete fix. Invoke before incu-way-prepare-pr on any change that touches SQL, an ORM, or a migration. Read-only.
---

# Database Review

A focused review of database access and schema changes. Database problems are often the root
cause of slow, wrong or insecure behavior, and they are expensive to fix once data exists.
PostgreSQL is the reference dialect; apply the same ideas to other relational engines and say
where a rule is dialect-specific.

This is an **assessment flow**. It keeps no `.ways/state.json`. It never connects to a
production database and never runs a migration. The report is shown in the conversation, and
saved to `docs/reviews/db-review-{slug}.md` only if the user asks. It may run **embedded** in
another flow. Fixes belong to the calling flow or a follow-up item.

---

## Repo eligibility check (before anything else)

Before Phase 0, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule, installed always-on)
for the current repo. If it matches, tell the user this repo is blacklisted from incu-way
and ask whether to proceed anyway (a one-off exception) or stop. Do not run any phase
until they answer. Missing file, or no match: proceed normally.

---

## Phase 0 - Scope

**Goal:** Know what database code is under review. Read-only.

1. Target: the branch diff against its base (default), a module, or a named migration.
2. Identify the engine, the access layer (raw SQL, query builder, ORM) and the migration tool.
3. List the changed queries, tables, indexes, constraints and migrations. For ORMs, identify
   the SQL they generate for the changed paths when it can be read from code or logs.
4. If an `EXPLAIN` is needed and only a non-production database is available, say what to
   run and ask the user to run it. Do not connect to production.

## Gate 1 - Scope

State the target, engine, access layer and the list of objects under review. Ask:
**"This is the scope of the database review. Confirm it before I assess."** **Stop until confirmed.**

## Phase 1 - Assess

Check in this order of severity.

1. **Security (critical):**
   - SQL built by string concatenation instead of parameters
   - grants broader than needed (`GRANT ALL` to application users), public schema left open
   - row-level security missing on multi-tenant tables, or policies that cannot use an index
   - sensitive columns (PII, card or account data) stored or logged in clear
2. **Correctness and data integrity (critical):**
   - money in floating point instead of exact numeric types
   - timestamps without timezone, mixed time zones
   - missing primary keys, foreign keys, NOT NULL or CHECK constraints
   - writes that are not idempotent where retries exist
3. **Query performance (high):**
   - filters and joins on unindexed columns, foreign keys without an index
   - composite index column order (equality first, then range)
   - N+1 patterns, `SELECT *` in production code, OFFSET pagination on large tables
   - inserts in a loop instead of batched
4. **Migrations (high):**
   - locks that block writes on large tables (index creation without the concurrent option,
     adding a column with a volatile default, type rewrites)
   - destructive steps with no rollback or no expand-contract plan
   - data backfill mixed into the schema change in one transaction
5. **Concurrency (medium):**
   - transactions held open across external API calls
   - inconsistent lock ordering (deadlock risk), missing row locking for read-modify-write
   - queue consumers without `SKIP LOCKED` or an equivalent
6. **Schema hygiene (medium):** inconsistent naming, ids too small for the expected volume,
   random UUIDs as clustered keys where ordering matters.

Rules: cite file and line for every finding, name the concrete failure mode, and state the
assumption when table size or traffic is unknown. Do not flag a missing index without saying
which query would use it.

## Gate 2 - Findings

```markdown
## Database review - {target}

**Summary:** {N} findings ({critical} critical, {high} high, {medium} medium)

### {SEVERITY} - {short title}
- **Where:** {file:line or migration}
- **Problem:** {what is wrong and the failure mode}
- **Fix:** {concrete change, with the index or SQL when useful}
- **Assumption:** {table size, traffic, engine version, if it matters}

### Checks to run on a non-production database
{EXPLAIN statements or queries the user should run}
```

Ask: **"Review the findings. Should I fix any of them?"** **Stop.**

---

## What NOT to do

- Do not connect to, query or migrate a production database.
- Do not edit code, commit, push or open PRs (use `incu-way-prepare-pr` for persistence).
- Do not recommend an index or rewrite without a query that benefits from it.
- Do not assume engine-specific features exist without checking the engine in Phase 0.
