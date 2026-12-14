---
name: incu-way-pr-radar
version: 0.1.2
description: Use to get a status radar of open pull requests and loose branches across one or many local repos (a workspace folder with several checkouts). For each repo it lists open PRs with author, age, review decision, mergeability and CI state, flags stale or blocked ones, finds local branches whose PR is already merged (safe to delete) or that have no PR, and reports repos whose default branch is behind the remote. Read-only. Invoke when the user asks what is open, what is stuck, what needs merging, or what to clean up.
---

# PR Radar

A read-only status sweep of pull requests and branches across the repos in a workspace.
It answers: what is open, what is stuck, what can be merged, what can be cleaned up.
It never merges, closes, retargets, deletes, pushes or commits anything. Acting on a
finding is a separate, explicit request from the user.

This is an **assessment flow**. It keeps no `.ways/state.json` and writes no files unless
the user asks for the report to be saved.

---

## Repo eligibility check (before anything else)

Before Phase 0, check `~/.ways/config.yaml`'s `blacklist` (format: incu-base's `global-config` rule, installed always-on)
for the current repo. If it matches, tell the user this repo is blacklisted from incu-way
and ask whether to proceed anyway (a one-off exception) or stop. Do not run any phase
until they answer. Missing file, or no match: proceed normally.

---

## Phase 0 - Discover

**Goal:** Know which repos are in scope. Read-only.

1. Ask for the root folder if it is not obvious. Default: the current working directory.
2. List git repos one level below the root (and the root itself if it is one). Skip any repo
   that matches the global `blacklist`.
3. For each repo, record the remote host. Use `gh` only for GitHub remotes. For any other host
   (GitLab, Bitbucket, internal), mark the repo "host not supported by this skill" and list its
   local branches only. Do not try other tools.
4. Check `gh auth status` once. If it fails, stop and tell the user.

## Gate 1 - Scope

Show the list of repos that will be scanned and those skipped (with the reason). Ask:
**"This is the scope of the sweep. Confirm it, or tell me what to add or drop."**
**Stop until the user confirms.**

## Phase 1 - Collect (read-only)

Per repo, in this order:

1. `git fetch --quiet origin` is the only command allowed to touch the network state of the
   checkout. Never pull, merge or switch branches.
2. Open PRs: number, title, author, head and base branch, draft flag, last update, review
   decision, mergeability, merge state status, check conclusions.
3. Local branches: for each, the PR that used that head (any state), whether it exists on the
   remote, last commit date.
4. How far the local default branch is behind `origin/<default>`.
5. Uncommitted changes and stash count (report only, never touch).

Do not judge a branch "ahead of main" by commit count alone. Squash and merge-commit flows
make that misleading. The PR state is the source of truth.

## Phase 2 - Classify

Apply these labels. A PR can carry several.

| Label | Rule |
|---|---|
| ready | mergeable, clean, CI green, approved or the repo has no review requirement |
| needs-review | clean and green but no review decision |
| blocked-conflict | mergeable is CONFLICTING |
| blocked-ci | any check failing |
| stacked | base branch is not the default branch or the integration branch used by the repo's merged PRs; merging it would not reach the integration branch |
| stale | no update for more than 30 days |
| draft | draft flag |
| external | author is not part of the repo's org or the user |

Infer the integration branch from the bases of recently merged PRs, not from the name alone.
For branches: **merged** (PR merged, safe to delete locally), **open** (has an open PR),
**orphan** (no PR and not on the remote: warn before any cleanup, it may hold unique work).

## Gate 2 - Report

Present the report, grouped by repo, most actionable first:

```markdown
## PR radar - {date}

### Needs action
| Repo | PR | Author | Labels | Why |

### Waiting on others
| Repo | PR | Author | Age | Waiting for |

### Branch hygiene
- Safe to delete (PR merged): {list}
- Orphan branches (verify before deleting): {list with commit counts}
- Repos behind remote: {repo: N commits}
- Uncommitted work: {repo: files}

### Skipped
{repos and reasons}
```

For each PR labelled ready, add one line saying what the user would be approving by merging
it (title, author, base branch). Ask: **"Want me to act on any of these? Name the PR or branch
and the action."** Merging, retargeting, closing and deleting are only done on an explicit
per-item answer, never inferred from a general "yes" or "all".

---

## What NOT to do

- Do not merge, close, retarget, rebase, delete branches, push or open PRs. Persistence of any
  kind goes through `incu-way-prepare-pr`, on the user's explicit request.
- Do not run `git pull`, `git checkout`, `git reset` or `git stash` in any repo.
- Do not post comments on PRs.
- Do not treat approval from one repo or one person as approval for another.
- Do not include personal data (emails, internal chat names) in any output meant for a public repo.
