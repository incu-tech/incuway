---
name: incu-way-silent-failures
version: 0.1.3
description: Use to hunt silent failures in new or changed code - empty catch blocks, swallowed errors, fallbacks that hide real failure, lost stack traces, missing timeouts, unhandled async errors, and logs that record without surfacing. Reviews the current branch diff or a named module and reports findings by severity with a concrete fix for each. Invoke before incu-way-prepare-pr on code that touches I/O, payments, auth, queues or integrations, or from incu-way-development / incu-way-bugs during validation. Read-only.
---

# Silent Failure Hunt

A focused review for code that fails without anyone noticing. Silent failures turn a clear
error into a wrong result discovered much later, which is the most expensive kind of bug,
especially in payment and integration code. This skill reports; it does not edit code.

This is an **assessment flow**. It keeps no `.ways/state.json`. The report is shown in the
conversation, and written to `docs/reviews/silent-failures-{slug}.md` only if the user asks.
It may run **embedded** in another flow, using that flow's branch.

---

## Repo eligibility check (before anything else)

Before Phase 0, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule, installed always-on)
for the current repo. If it matches, tell the user this repo is blacklisted from incu-way
and ask whether to proceed anyway (a one-off exception) or stop. Do not run any phase
until they answer. Missing file, or no match: proceed normally.

---

## Phase 0 - Scope

**Goal:** Know exactly what code is under review. Read-only.

1. Target: the current branch diff against its base (default), a named module, or a file list.
2. Identify the language and the error-handling idioms in use (exceptions, result types,
   error returns, promises, callbacks). Read how the repo already handles errors before judging.
3. List the I/O boundaries touched: network, DB, filesystem, queues, third-party SDKs.

## Gate 1 - Scope

State the target, the languages and the boundaries found. Ask: **"This is the scope of the
review. Confirm it before I hunt."** **Stop until confirmed.**

## Phase 1 - Hunt

Check each target against these classes. Cite file and line for every finding.

1. **Swallowed errors:** empty catch or except, errors turned into null, empty list or a
   default with no signal, ignored returned errors.
2. **Dangerous fallbacks:** `.catch(() => [])`, `|| default` on a failed call, "graceful"
   paths that make the next failure harder to trace. Ask: would a caller want to know?
3. **Weak logging:** log-and-continue where the caller must act, missing context (ids,
   inputs, cause), wrong severity, secrets or PII in the message.
4. **Lost propagation:** generic rethrow that drops the cause or stack, wrapping that hides
   the original type, error codes not mapped.
5. **Async gaps:** unawaited promises, fire-and-forget tasks, missing rejection handlers,
   errors thrown inside callbacks or threads that nobody observes.
6. **Missing guards:** no timeout or retry bound on I/O, no rollback or compensation around
   multi-step writes, partial success reported as success.
7. **Misleading success:** functions that return success after a skipped step, health checks
   that cannot fail, tests that assert only "does not throw".

Rules:
- A broad catch is acceptable when it logs with context and rethrows or returns an explicit
  failure. Do not flag intentional, documented best-effort cleanup.
- Do not report style preferences. Each finding must name a concrete way the failure stays hidden.
- If you cannot tell whether a caller handles the error, say so as an open question rather
  than assuming either way.

## Gate 2 - Findings

```markdown
## Silent failure review - {target}

**Summary:** {N} findings ({critical} critical, {important} important, {minor} minor)

### {SEVERITY} - {short title}
- **Where:** {file:line}
- **How it hides:** {the mechanism}
- **Impact:** {what goes wrong downstream}
- **Fix:** {concrete change}

### Open questions
{things that could not be verified}
```

Severity: **critical** = money, data integrity, security or auth can be wrong with no signal;
**important** = wrong result or hard-to-diagnose failure in a normal path; **minor** = weak
signal in a rare path. Ask: **"Review the findings. Should I fix any of them?"** Fixes are done
in the calling flow or a follow-up item, not by this skill. **Stop.**

---

## What NOT to do

- Do not edit code, commit, push or open PRs (use `incu-way-prepare-pr` for persistence).
- Do not report an issue without file, line and a mechanism.
- Do not assume a control exists because of a name.
