# Test-case catalog format (`TEST-CASES.md`)

The catalog of one PRD (or one bug) lives next to it: `{docs.prds}/TEST-CASES.md` or
`{docs.bugs}/TEST-CASES.md` (paths from `.ways/testing.yaml`). The reference example is **the most
recent catalog listed in the index** (`docs.index`); when in doubt, copy its structure.

`testing_tools.py check` validates everything mechanical in this document. The labels below are the
ones for `catalog.language: es` (the default); the `en` equivalents are in the table at the end.

Why this format:
- **Markdown with Gherkin scenarios in the catalog language.** Product reads it, and it translates
  almost line by line into an E2E test: *Given* is data and login, *When* the navigation, *Then* the
  assertions. No `.feature` files or Cucumber runner.
- **Stable IDs.** The ID goes at the start of the test name (`test("REP-PER-015 · …")`), so case ↔
  test is traceable both ways and the catalog grows without renumbering. **An ID is never deleted,
  renumbered or reused** — a case that stops applying is marked obsolete.

## Sections (in this order, numbered exactly `## 1.` … `## 7.`; `## 8.` is optional)

### 1. Header
- `**Rutas:** /route, /other-route` — the screens this catalog covers. One line, comma separated.
  The index and `testing_tools.py impact` read it; without it the routes are guessed from the
  backticked `/paths` of this section.
- `**Actualizado:** dd/mm/aaaa` — date of the last change to the catalog. Update it on every edit
  (the index shows it; it is not taken from git so the index stays deterministic).
- **Alcance** — screen(s), roles, what is out of scope.
- **Fuentes leídas** — PRD, code and tests, with backticked paths (`impact --files` matches them).
- **Convenciones** — types, priorities, ID areas, what each «Cobertura actual» value means.
- Optional `Antecedente:` link to an earlier catalog this one extends.

Types: **Feliz**, **Error**, **Borde**, **Extremo**. Priority: **Alta** (breaks the screen,
privacy, wrong management numbers), **Media**, **Baja** (cosmetic).

IDs: `{PREFIX}-{AREA}-{NNN}`. The prefix (2–5 uppercase letters/digits) belongs to **one** catalog —
check with `testing_tools.py next-id PREFIX-AREA`, which also returns the next free number. Usual
areas: `ACC` access and roles · `PER` period/filters · `TZ` time zone · `VAL` validations · `CAL`
calculations · `DIS` data display · `NAV` navigation · `DAT` odd data · `A11Y` accessibility and
responsive · `SEG` security and privacy · `INF` infrastructure · `REG` regression. Add
`catalog.areas_extra` from the config or what the screen needs.

### 2. Index table
One row per case, **nine columns, exactly these**:

```markdown
| ID | Caso | Tipo | Prioridad | Rol | FR | Nivel sugerido | Cobertura actual | Estado |
|---|---|---|---|---|---|---|---|---|
| REP-PER-015 | Fecha sin forma de fecha rompe la página (bug B1) | Error | Alta | ambos | 8 | E2E | Sin test · sin evidencia | Vigente |
```

- **Nivel sugerido:** `E2E`, `Unitario`, `Ambos`, `Agente` (only a conversation with a real LLM agent
  shows it — an eval outside CI, for MCP/agent features) or `Manual` (nothing automatable). Whatever
  depends on the server clock ("today") goes to a unit test with `now` injected — E2E cannot pin the
  server's time. For features without a screen, say in «Convenciones» what E2E means there.
- **Cobertura actual** — exactly one of four forms; manual evidence **never** counts as covered:

| Value | Meaning | What happens |
|---|---|---|
| `{file} › {test name}` | An automated test carries the case ID | Runs in validation. `check` verifies the file exists and that some test carries the ID. If the test exists but its name lacks the ID, append `(sin ID: agregar)`: `check` warns until the ID is added. Several tests: separate them with `; ` |
| `Parcial: …` | A test covers part of the case | Complete it; say what is missing |
| `Manual previa: {source} · a formalizar` | Someone tested it by hand and there is a record, but no automated test | Cite the source (file › section, or PR #n) and summarize how it was tested. Create the test; until then it counts as pending |
| `Sin test · sin evidencia` | No test and no trace that it was tested | Create the test and run it when it applies |

  `—` is no longer valid. Evidence that cannot be cited is "sin evidencia": never assume something
  was tested. Where to look, in order (`testing_tools.py evidence` does the searching):
  1. existing tests without the case ID (by route, UI text, or core function) — if they cover the
     case, add the ID to the test name and it becomes "with test";
  2. `TESTING.md` of earlier PRDs (manual scenarios, validation tables) — the most common source;
  3. the merged PR (`gh pr view {n}`: evidence section, screenshots) — the source that lasts;
  4. bug documents under `docs.bugs` (reproduction, fix validation);
  5. the local `evidence/` folder — git-ignored, so only a hint: cite the PR it was attached to.
- **Estado** — one of:
  - `Vigente`
  - `Modificado por {ticket} (dd/mm/aaaa)` — a later PRD or bug changed the expected behavior
  - `Obsoleto por {ticket} (dd/mm/aaaa)` — optionally `; Reemplazado por {ID}` (must exist in some
    catalog). **An obsolete case cannot have an active test carrying its ID**: delete the test or
    rename it to the replacing ID.

### 3. Cases by use case
One subsection per area (`### 3.1 Acceso y roles (REP-ACC)`), one block per case:

````markdown
```gherkin
# REP-PER-007 · Borde · Alta · ambos · FR 8
Esquema del escenario: Un rango de exactamente 366 días se acepta
  Dado que soy Ana E2E
  Cuando abro "/reportes?desde=<desde>&hasta=<hasta>"
  Entonces veo las métricas sin error
  Y el período mostrado es «<etiqueta>»

  Ejemplos:
    | desde      | hasta      | etiqueta                |
    | 2025-01-01 | 2026-01-01 | 01/01/2025 – 01/01/2026 |
```
````

- First line: `# ID · Tipo · Prioridad · Rol · FR` (plus `— bug Bn` or `— Pregunta abierta Q-nn`). When
  the status is not `Vigente`, the first line **repeats it**: `… · FR 8 · Modificado por TS-140 (03/12/2026)`.
- `Escenario` for one case; `Esquema del escenario` + `Ejemplos:` when only the data changes.
- Expected values **calculated**, and texts exactly as the UI shows them («19 h», «59%», «—»).
- If the result depends on an open question, write «según el código, …» and reference the Q.
- **History of a changed case.** The new scenario replaces the old one; the old one stays below as
  comments, with the reason. The index's change log reads `# Motivo:` (or, if absent, `# Antes`):

  ````markdown
  ```gherkin
  # REP-PER-007 · Borde · Alta · ambos · FR 8 · Modificado por TS-140 (03/12/2026)
  Escenario: Un rango de exactamente 731 días se acepta
    ...
  # Motivo: TS-140 FR 3 amplía el rango máximo a dos años.
  # Antes (TS-132): el máximo era 366 días.
  #   Escenario: Un rango de exactamente 366 días se acepta …
  ```
  ````
- **Prior coverage note** for `Manual previa`:
  ```
  # REP-ACC-004 · Feliz · Alta · user · FR 2
  # Cobertura previa: prueba manual con usuario user, documentada en
  # docs/prds/0xx/TESTING.md › Escenario 3 y con captura en el PR #NN.
  # A formalizar: falta el test automatizado.
  ```
- **Regression case left by a bug:** `Origen: bug {id}` in the first Gherkin line and in the «Caso»
  column (`… (Origen: bug 141)`), with a new ID of the owning catalog's prefix (`next-id`).

### 4. Test data needed
What to add to the E2E fixtures (`e2e.fixtures` in the config) to cover the new cases, in tables:
people, catalogs/master data, and entries. Rules that hold everywhere:
- **Fixed past** dates, never relative to today.
- If a dataset already has assertions, add a new one instead of touching its numbers.
- Say which existing assertions change (for example the order of a table when people are added).
- What the UI cannot create goes in directly (SQL or API) — mind the database constraints.

### 5. Open questions
```markdown
| # | Pregunta | Dónde se ve | Casos |
|---|---|---|---|
| Q-01 | … (con path:línea) | … | REP-TZ-007 |
```
When answered, prefix the question with `**Respondida (dd/mm):** decision.` and record it in the PRD.

### 6. Possible bugs found
```markdown
| # | Severidad | Confianza | Qué pasa | Dónde | Por qué es un bug | Caso |
|---|---|---|---|---|---|---|
| B1 | Alta | Confirmado (script aislado) | … | `page.tsx:41` → … | … | REP-PER-015 |
```
Confidence: `Confirmado por lectura`, `Confirmado (script aislado)`, `Probable`, `A verificar en
runtime`. When fixed, prefix «Qué pasa» with `**Corregido (dd/mm):** how and with which test.`
Other catalogs reference these as `010 B1` / `010 Q-16` (folder number + ID); `check --all`
verifies the target exists.

### 7. Summary
- Cases by area (table) and by type × priority (table with totals).
- Coverage: with test, partial, prior manual · to formalize, no test (`testing_tools.py coverage`).
- **Tests to create**, two groups ordered by priority: «Manual previa · a formalizar» and «Sin
  evidencia».
- **Automate first (10–15):** `# | Caso | Por qué`, prioritizing bugs, privacy, management numbers
  and what only an E2E can prove (real time zone, payload, navigation).

### 8. Automated (added by `incu-way-test-cycle`)
Table `Caso | Test` with what is already automated, and the date.

## Language table (`catalog.language`)

| es | en |
|---|---|
| Feliz / Error / Borde / Extremo | Happy / Error / Edge / Extreme |
| Alta / Media / Baja | High / Medium / Low |
| E2E / Unitario / Ambos / Agente / Manual | E2E / Unit / Both / Agent / Manual |
| Vigente | Active |
| Modificado por / Obsoleto por / Reemplazado por | Modified by / Obsolete by / Replaced by |
| Parcial: / Manual previa: … · a formalizar / Sin test · sin evidencia | Partial: / Prior manual: … · to formalize / No test · no evidence |
| Origen: bug | Origin: bug |
| Motivo / Antes | Reason / Before |
| **Rutas:** / **Actualizado:** | **Routes:** / **Updated:** |
| Dado / Cuando / Entonces / Y | Given / When / Then / And |

Column headers and section titles may be translated; `check` only relies on the section numbers, the
column order and the values above.
