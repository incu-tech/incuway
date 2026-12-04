# E2E principles (any repo)

The project's own lessons — infrastructure, ports, fixtures, locators that failed — live in the
repo's playbook (`docs.playbook` in `.ways/testing.yaml`, usually `docs/testing/e2e-playbook.md`).
Read it first. These are the rules that hold everywhere; when you learn something repo-specific, add
it to the playbook, not here.

## Infrastructure
- E2E runs against an **isolated** database with seeded data (`e2e.isolated_db`). Never against a
  shared database or production. If the guard (`e2e.guard`) aborts, do not bypass it.
- If a required service (Docker, a database container) is down, ask the person to start it. Do not
  start or kill processes you did not start.
- Never commit credentials for test users: generate them per run.

## Data
- **Fixed past** dates, never relative to today — except the default period, which the test computes
  the same way the app does.
- Prefer a new person/dataset over editing data that existing assertions depend on. When you must add
  to shared data, update every assertion whose numbers or order change.
- What the UI cannot create goes in directly (SQL/API) in the setup; mind the database constraints.

## Writing tests
- Test name = **catalog ID** + description (`test("REP-PER-015 · …")`). A loop over the Gherkin
  `Ejemplos:` rows generates one test per row when the rows are independent.
- Translate the Gherkin as is: *Given* → data and login, *When* → navigation, *Then* → assertions.
- **Privacy = what travels, not what is shown.** Capture the document and the data responses and
  assert the forbidden value is not in them. Always add a positive control with the role that may see
  it.
- **Injection:** listen for dialogs and for requests to the payload's URL; assert hostile text renders
  literally and never reaches styles or markup.
- Prefer role/label/test-id locators over text that includes decorations (avatars, hints).

## A regression test must fail without the fix
After it passes, disable the fix temporarily (copy the files aside, edit, run only those tests with
`commands --role e2e_single --ids "ID|ID"`, restore). If the test passes without the fix, it protects
nothing — rewrite it. This also turns "probable" bugs into confirmed ones.

## Evidence
- Screenshots in the feature's evidence folder (`docs.evidence`, git-ignored), numbered in reading
  order; attach them to the PR (that is the source that lasts).
- Wait for async content (charts, lazy lists) to be drawn before capturing.
- For a one-off capture, a temporary spec that you delete when done.

## Unit tests next to E2E
- Whatever depends on the server clock goes to a unit test with `now` injected: E2E cannot pin the
  server's time.
- Keep logic out of framework entry files that cannot export helpers; test it in a sibling module.
