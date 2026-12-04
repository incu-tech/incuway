"""Tests for testing_tools.py — one fixture repo per scenario, one failing case per check rule.

Run:  python3 -m unittest discover -s skills/incu-way-test-catalog/scripts/tests -v
Standard library only (PyYAML is optional; the built-in YAML subset parser is tested too).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "testing_tools.py")
SKILL = os.path.abspath(os.path.join(HERE, "..", ".."))

spec = importlib.util.spec_from_file_location("testing_tools", SCRIPT)
tt = importlib.util.module_from_spec(spec)
sys.modules["testing_tools"] = tt
spec.loader.exec_module(tt)

CONFIG = textwrap.dedent("""\
    # comment line
    dod: CLAUDE.md#definition-of-done
    docs:
      prds: docs/prds/{slug}
      bugs: docs/bugs/{id}-{slug}
      index: docs/testing/INDEX.md
      playbook: docs/testing/e2e-playbook.md
      evidence: "{feature_dir}/evidence"
    commands:                       # status: ok | pendiente | no aplica
      verify:     { run: pnpm verify, status: ok, includes: [typecheck, lint, unit] }
      typecheck:  { run: pnpm typecheck, status: ok }
      lint:       { run: pnpm lint, status: ok }
      unit:       { run: pnpm test, status: ok }
      e2e:        { run: pnpm test:e2e, status: ok, before: pnpm e2e:db }
      e2e_single: { run: 'pnpm exec playwright test -g "{ids}"', status: ok }
      mutation:   { status: no aplica, reason: "no mutation testing in this repo" }
      coverage:   { status: pendiente }
      script:     { run: pnpm exec tsx -e, status: ok }
    checks:
      - { name: Snyk Code, how: "MCP snyk_code_scan" }
      - { name: Manual test, how: persona }
    e2e:
      dir: e2e
    catalog:
      language: es
    """)


def catalog(prefix: str, title: str, rows: list[str], scenarios: list[str] | None = None,
            routes: str = "/metricas", extra_bugs: str = "", extra_q: str = "", header_extra: str = "",
            sources: str = "`app/(dashboard)/metricas/page.tsx`, `lib/core/metrics.ts`") -> str:
    ids = [r.split("|")[1].strip() for r in rows]
    if scenarios is None:
        scenarios = [f"```gherkin\n# {i} · Feliz · Alta · ambos · FR 1\nEscenario: caso {i}\n  Dado que soy Ana\n"
                     f"  Cuando abro \"{routes.split(',')[0]}\"\n  Entonces veo «Resumen»\n```" for i in ids]
    return textwrap.dedent(f"""\
        # TEST-CASES — {title}

        ## 1. Encabezado
        **Rutas:** {routes}
        **Actualizado:** 01/12/2026
        {header_extra}
        ### Fuentes leídas
        {sources}

        ## 2. Tabla índice
        | ID | Caso | Tipo | Prioridad | Rol | FR | Nivel sugerido | Cobertura actual | Estado |
        |---|---|---|---|---|---|---|---|---|
        """) + "\n".join(rows) + "\n\n## 3. Casos\n\n" + "\n\n".join(scenarios) + textwrap.dedent(f"""

        ## 4. Datos de prueba
        Nada.

        ## 5. Preguntas abiertas
        | # | Pregunta | Dónde se ve | Casos |
        |---|---|---|---|
        | Q-01 | ¿Algo? | x | {ids[0]} |
        {extra_q}
        ## 6. Posibles bugs encontrados
        | # | Severidad | Confianza | Qué pasa | Dónde | Por qué es un bug | Caso |
        |---|---|---|---|---|---|---|
        | B1 | Alta | Probable | algo | x | y | {ids[0]} |
        {extra_bugs}
        ## 7. Resumen
        Nada.
        """)


def row(cid, title="Caso", type_="Feliz", prio="Alta", fr="1", level="E2E",
        cov="Sin test · sin evidencia", status="Vigente"):
    cells = [cid, title, type_, prio, "ambos", fr, level, cov]
    if status is not None:
        cells.append(status)
    return "| " + " | ".join(cells) + " |"


class Repo:
    """A throwaway repo laid out like a project that adopted the testing skills."""

    def __init__(self, config: str | None = CONFIG):
        self.root = tempfile.mkdtemp(prefix="tt-")
        if config is not None:
            self.write(".ways/testing.yaml", config)

    def write(self, rel: str, text: str):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)

    def read(self, rel: str) -> str:
        with open(os.path.join(self.root, rel), encoding="utf-8") as fh:
            return fh.read()

    def run(self, *argv) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = tt.main(["--root", self.root, *argv])
            except SystemExit as exc:  # die()
                code = exc.code if isinstance(exc.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


def good_repo() -> Repo:
    r = Repo()
    r.write("docs/prds/052-metricas/TEST-CASES.md", catalog("MET", "Métricas (TS-132)", [
        row("MET-PER-001", cov="e2e/metricas-casos.spec.ts › MET-PER-001"),
        row("MET-PER-002", prio="Media", cov="Manual previa: docs/prds/040-x/TESTING.md › Escenario 3; PR #12 · a formalizar"),
        row("MET-PER-003", prio="Baja"),
        row("MET-CAL-001", cov="Parcial: e2e/metricas-casos.spec.ts (solo el total)"),
    ]))
    r.write("docs/prds/054-proyectos/TEST-CASES.md", catalog("MPC", "Proyectos (TS-138)", [
        row("MPC-PRY-001", cov="e2e/metricas-casos.spec.ts › MPC-PRY-001"),
        row("MPC-PRY-002", title="Ver 052 B1"),
    ], routes="/metricas/proyectos", header_extra="Antecedente: 052 B1 y 052 Q-01\n"))
    r.write("e2e/metricas-casos.spec.ts", textwrap.dedent("""\
        import { test, expect } from "@playwright/test";
        test("MET-PER-001 · rango válido", async ({ page }) => {});
        test("MPC-PRY-001 · tabla de proyectos", async ({ page }) => {});
        """))
    r.write("docs/prds/040-x/TESTING.md", "# Testing\n\n## Escenario 3\nAbrir /metricas y ver «Resumen».\n")
    r.write("docs/bugs/137-jornada/BUG.md", "# Bug\n\n## Reproducción\nEn /metricas el Resumen muestra 9 h.\n")
    r.write("docs/bugs/138-ruido/BUG.md", "# Bug\n\nEn /metricas algo no relacionado.\n")
    r.write("docs/prds/030-otra/TESTING.md", "# Testing\n\n## Escenario 1\nVer «Resumen» en /feriados.\n")
    assert r.run("index")[0] == 0
    return r


class YamlTests(unittest.TestCase):
    def test_mini_yaml_reads_the_config_subset(self):
        cfg = tt.mini_yaml(CONFIG)
        self.assertEqual(cfg["docs"]["prds"], "docs/prds/{slug}")
        self.assertEqual(cfg["commands"]["verify"]["includes"], ["typecheck", "lint", "unit"])
        self.assertEqual(cfg["commands"]["e2e_single"]["run"], 'pnpm exec playwright test -g "{ids}"')
        self.assertEqual(cfg["commands"]["mutation"]["status"], "no aplica")
        self.assertEqual(cfg["checks"][0], {"name": "Snyk Code", "how": "MCP snyk_code_scan"})
        self.assertEqual(cfg["docs"]["evidence"], "{feature_dir}/evidence")

    def test_mini_yaml_reads_the_shipped_template(self):
        with open(os.path.join(SKILL, "templates", "testing.template.yaml"), encoding="utf-8") as fh:
            cfg = tt.mini_yaml(fh.read())
        for role in tt.ROLES:
            self.assertIn(role, cfg["commands"], role)
        self.assertIn("language", cfg["catalog"])

    def test_mini_yaml_block_lists_of_maps(self):
        cfg = tt.mini_yaml("checks:\n  - name: A\n    how: x\n  - name: B\n    how: y\nlist:\n  - a\n  - 'b c'\n")
        self.assertEqual(cfg["checks"], [{"name": "A", "how": "x"}, {"name": "B", "how": "y"}])
        self.assertEqual(cfg["list"], ["a", "b c"])


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.repo = good_repo()

    def tearDown(self):
        self.repo.cleanup()

    def assertFails(self, needle: str, *argv):
        code, out, err = self.repo.run("check", "--all", *argv)
        self.assertEqual(code, 1, out + err)
        self.assertIn(needle, out + err)

    def test_clean_repo_passes(self):
        code, out, err = self.repo.run("check", "--all")
        self.assertEqual(code, 0, out + err)
        self.assertIn("OK", out)

    def test_single_catalog_passes(self):
        code, out, _ = self.repo.run("check", os.path.join(self.repo.root, "docs/prds/052-metricas/TEST-CASES.md"))
        self.assertEqual(code, 0, out)

    def test_catalog_outside_repo_is_refused(self):
        code, _, err = self.repo.run("check", "/etc/hosts")
        self.assertEqual(code, 2)
        self.assertIn("outside the repo root", err)

    def test_missing_index(self):
        os.remove(os.path.join(self.repo.root, "docs/testing/INDEX.md"))
        self.assertFails("does not exist — run `testing_tools.py index`")

    def test_index_edited_by_hand_is_stale(self):
        p = "docs/testing/INDEX.md"
        self.repo.write(p, self.repo.read(p) + "\nnota a mano\n")
        self.assertFails("out of date or was edited by hand")

    def test_catalog_not_in_index(self):
        self.repo.write("docs/bugs/200-nuevo/TEST-CASES.md", catalog("BUG", "Bug nuevo", [row("BUG-REG-001")]))
        self.assertFails("docs/bugs/200-nuevo/TEST-CASES.md is not listed in docs/testing/INDEX.md")

    def test_index_lists_missing_catalog(self):
        shutil.rmtree(os.path.join(self.repo.root, "docs/prds/054-proyectos"))
        self.repo.write("e2e/metricas-casos.spec.ts", 'test("MET-PER-001 · x", () => {});\n')
        self.assertFails("lists docs/prds/054-proyectos/TEST-CASES.md, which does not exist")

    def test_prefix_used_by_two_catalogs(self):
        self.repo.write("docs/prds/060-otro/TEST-CASES.md", catalog("MET", "Otro", [row("MET-ZZZ-001")]))
        self.repo.run("index")
        self.assertFails("prefix MET is used by more than one catalog")

    def test_counts_mismatch_after_catalog_change(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace("| MET-PER-003 | Caso | Feliz | Baja | ambos | 1 | E2E | Sin test · sin evidencia | Vigente |",
                                                     "| MET-PER-003 | Caso | Feliz | Baja | ambos | 1 | E2E | Sin test · sin evidencia | Modificado por TS-200 (02/12/2026) |"))
        self.assertFails("out of date")

    def test_invalid_status(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace("| Baja | ambos | 1 | E2E | Sin test · sin evidencia | Vigente |",
                                                     "| Baja | ambos | 1 | E2E | Sin test · sin evidencia | Modificado por TS-200 |"))
        self.repo.run("index")
        self.assertFails("MET-PER-003: invalid status")

    def test_obsolete_replaced_by_missing_id(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace(
            "| Baja | ambos | 1 | E2E | Sin test · sin evidencia | Vigente |",
            "| Baja | ambos | 1 | E2E | Sin test · sin evidencia | Obsoleto por TS-200 (02/12/2026); Reemplazado por MPC-PRY-099 |"))
        self.repo.run("index")
        self.assertFails("replaced by MPC-PRY-099, which does not exist in any catalog")

    def test_test_names_unknown_id(self):
        self.repo.write("e2e/extra.spec.ts", 'test("MET-PER-777 · no existe", () => {});\n')
        self.assertFails("names MET-PER-777, which is not in any catalog")

    def test_test_names_obsolete_id(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        text = self.repo.read(p).replace(
            "| MET-PER-001 | Caso | Feliz | Alta | ambos | 1 | E2E | e2e/metricas-casos.spec.ts › MET-PER-001 | Vigente |",
            "| MET-PER-001 | Caso | Feliz | Alta | ambos | 1 | E2E | e2e/metricas-casos.spec.ts › MET-PER-001 | Obsoleto por TS-200 (02/12/2026); Reemplazado por MPC-PRY-001 |")
        text = text.replace("# MET-PER-001 · Feliz · Alta · ambos · FR 1",
                            "# MET-PER-001 · Feliz · Alta · ambos · FR 1 · Obsoleto por TS-200 (02/12/2026)\n# Motivo: la tabla se movió")
        self.repo.write(p, text)
        self.repo.run("index")
        self.assertFails("names MET-PER-001, which is obsolete")

    def test_cross_reference_to_missing_bug(self):
        p = "docs/prds/054-proyectos/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace("Antecedente: 052 B1", "Antecedente: 052 B9"))
        self.repo.run("index")
        self.assertFails("references 052 B9, which does not exist")

    def test_empty_coverage_dash(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace("| Baja | ambos | 1 | E2E | Sin test · sin evidencia |",
                                                     "| Baja | ambos | 1 | E2E | — |"))
        self.repo.run("index")
        self.assertFails("cases with empty coverage")

    def test_manual_without_source(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace(
            "Manual previa: docs/prds/040-x/TESTING.md › Escenario 3; PR #12 · a formalizar",
            "Manual previa: · a formalizar"))
        self.repo.run("index")
        self.assertFails("'Manual previa:' without a source")

    def test_manual_without_to_formalize(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace("; PR #12 · a formalizar", "; PR #12"))
        self.repo.run("index")
        self.assertFails("must end with '· a formalizar'")

    def test_cites_missing_test_file(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace("e2e/metricas-casos.spec.ts › MET-PER-001",
                                                     "e2e/no-existe.spec.ts › MET-PER-001"))
        self.repo.run("index")
        self.assertFails("cites e2e/no-existe.spec.ts, which does not exist")

    def test_cited_test_without_id_is_a_warning_and_strict_error(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace("e2e/metricas-casos.spec.ts › MET-PER-001", "E2E «FR 1»"))
        self.repo.write("e2e/metricas-casos.spec.ts", 'test("FR 1 · rango válido", () => {});\n'
                        'test("MPC-PRY-001 · tabla", () => {});\n')
        self.repo.run("index")
        code, out, _ = self.repo.run("check", "--all")
        self.assertEqual(code, 0, out)
        self.assertIn("cite a test that does not carry the case ID", out)
        self.assertFails("cite a test that does not carry the case ID", "--strict")

    def test_missing_status_column_legacy(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace(" | Vigente |", " |").replace(" | Estado |", " |"))
        self.repo.run("index")
        self.assertFails("rows without the status column")

    def test_missing_section_duplicate_and_orphans(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        text = self.repo.read(p).replace("## 4. Datos de prueba", "## Datos de prueba")
        text = text.replace(row("MET-PER-003", prio="Baja"), row("MET-PER-003", prio="Baja") + "\n" + row("MET-PER-003", prio="Baja")
                            + "\n" + row("MET-PER-009"))
        self.repo.write(p, text)
        self.repo.run("index")
        code, out, _ = self.repo.run("check", "--all")
        self.assertEqual(code, 1)
        self.assertIn("missing section '## 4.", out)
        self.assertIn("duplicated IDs in the index: MET-PER-003", out)
        self.assertIn("in the index without a Gherkin scenario: MET-PER-009", out)

    def test_invalid_type_and_priority(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        self.repo.write(p, self.repo.read(p).replace("| MET-PER-003 | Caso | Feliz | Baja |", "| MET-PER-003 | Caso | Happy | Urgente |"))
        self.repo.run("index")
        self.assertFails("MET-PER-003: invalid type 'Happy'")

    def test_config_rules(self):
        self.repo.write(".ways/testing.yaml", CONFIG.replace("status: pendiente", "status: maybe")
                        .replace('run: \'pnpm exec playwright test -g "{ids}"\'', "run: pnpm exec playwright test"))
        code, out, _ = self.repo.run("check", "--all")
        self.assertEqual(code, 1)
        self.assertIn("commands.coverage.status 'maybe'", out)
        self.assertIn("e2e_single.run must contain the {ids} placeholder", out)

    def test_template_placeholders_are_reported(self):
        with open(os.path.join(SKILL, "templates", "testing.template.yaml"), encoding="utf-8") as fh:
            self.repo.write(".ways/testing.yaml", fh.read())
        code, out, _ = self.repo.run("check", "--all", "--strict")
        self.assertIn("still has template placeholders", out)
        self.assertIn("dod", out)

    def test_no_config_stops_and_points_to_init(self):
        os.remove(os.path.join(self.repo.root, ".ways/testing.yaml"))
        code, _, err = self.repo.run("check", "--all")
        self.assertEqual(code, 2)
        self.assertIn("incu-way-init", err)


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.repo = good_repo()

    def tearDown(self):
        self.repo.cleanup()

    def test_index_lists_catalogs_with_counts(self):
        idx = self.repo.read("docs/testing/INDEX.md")
        self.assertIn("No editar a mano", idx)
        self.assertIn("| MET | docs/prds/052-metricas/TEST-CASES.md | PRD | TS-132 | /metricas | 1 | 4 | 0 | 0 | 1 | 1 | 1 | 1 | 01/12/2026 |", idx)
        self.assertIn("| MPC | docs/prds/054-proyectos/TEST-CASES.md | PRD | TS-138 | /metricas/proyectos |", idx)
        self.assertIn("Sin cambios entre catálogos todavía.", idx)

    def test_index_change_log_takes_reason_from_history(self):
        p = "docs/prds/052-metricas/TEST-CASES.md"
        text = self.repo.read(p).replace(
            "| MET-PER-003 | Caso | Feliz | Baja | ambos | 1 | E2E | Sin test · sin evidencia | Vigente |",
            "| MET-PER-003 | Caso | Feliz | Baja | ambos | 1 | E2E | Sin test · sin evidencia | Modificado por TS-200 (02/12/2026) |")
        text = text.replace("# MET-PER-003 · Feliz · Alta · ambos · FR 1",
                            "# MET-PER-003 · Feliz · Alta · ambos · FR 1 · Modificado por TS-200 (02/12/2026)")
        text = text.replace("Escenario: caso MET-PER-003", "Escenario: caso MET-PER-003\n# Antes (TS-132): el máximo era 366 días.")
        self.repo.write(p, text)
        self.repo.run("index")
        idx = self.repo.read("docs/testing/INDEX.md")
        self.assertIn("| 02/12/2026 | MET-PER-003 | Modificado | TS-200 | — | el máximo era 366 días. |", idx)
        self.assertEqual(self.repo.run("check", "--all")[0], 0)

    def test_index_is_deterministic(self):
        first = self.repo.read("docs/testing/INDEX.md")
        self.repo.run("index")
        self.assertEqual(first, self.repo.read("docs/testing/INDEX.md"))

    def test_empty_repo_index(self):
        r = Repo()
        try:
            self.assertEqual(r.run("index")[0], 0)
            self.assertIn("Todavía no hay catálogos.", r.read("docs/testing/INDEX.md"))
            self.assertEqual(r.run("check", "--all")[0], 0)
        finally:
            r.cleanup()

    def test_english_vocabulary(self):
        r = Repo(CONFIG.replace("language: es", "language: en"))
        try:
            r.run("index")
            idx = r.read("docs/testing/INDEX.md")
            self.assertIn("# Test case index", idx)
        finally:
            r.cleanup()


class ImpactEvidenceCoverageTests(unittest.TestCase):
    def setUp(self):
        self.repo = good_repo()

    def tearDown(self):
        self.repo.cleanup()

    def test_impact_by_route_matches_parent_and_child_routes(self):
        code, out, _ = self.repo.run("impact", "--routes", "/metricas")
        self.assertEqual(code, 0)
        self.assertIn("### MET", out)
        self.assertIn("### MPC", out)

    def test_impact_by_child_route_only_hits_owner_and_parent(self):
        code, out, _ = self.repo.run("impact", "--routes", "/metricas/proyectos", "--json")
        data = json.loads(out)
        self.assertEqual({d["prefix"] for d in data}, {"MET", "MPC"})

    def test_impact_narrowed_by_frs_and_areas(self):
        code, out, _ = self.repo.run("impact", "--routes", "/metricas", "--frs", "MET:1", "--areas", "CAL", "--json")
        data = {d["prefix"]: d for d in json.loads(out)}
        self.assertEqual([c["id"] for c in data["MET"]["cases"]], ["MET-CAL-001"])

    def test_impact_accepts_space_separated_lists(self):
        code, out, _ = self.repo.run("impact", "--files", "lib/core/metrics.ts", "app/x.ts", "--routes", "/metricas", "/otra", "--json")
        self.assertEqual(code, 0)
        self.assertIn("MET", {d["prefix"] for d in json.loads(out)})

    def test_coverage_prints_type_by_priority_matrix(self):
        code, out, _ = self.repo.run("coverage", "--all")
        self.assertIn("| Tipo | Alta | Media | Baja | Total |", out)
        self.assertIn("| Feliz | 2 | 1 | 1 | 4 |", out)
        code, out, _ = self.repo.run("coverage", "--all", "--json")
        data = {d["prefix"]: d for d in json.loads(out)}
        self.assertEqual(data["MET"]["typeByPriority"], {"Feliz/Alta": 2, "Feliz/Media": 1, "Feliz/Baja": 1})

    def test_impact_no_catalog(self):
        code, out, _ = self.repo.run("impact", "--routes", "/feriados")
        self.assertEqual(code, 0)
        self.assertIn("No catalog covers this", out)

    def test_impact_by_file(self):
        code, out, _ = self.repo.run("impact", "--files", "lib/core/metrics.ts", "--json")
        self.assertIn("MET", {d["prefix"] for d in json.loads(out)})

    def test_evidence_for_case_finds_testing_md_and_bug_docs(self):
        code, out, _ = self.repo.run("evidence", "--case", "MET-PER-003", "--no-gh", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)["candidates"]
        self.assertTrue(any(h["file"] == "docs/prds/040-x/TESTING.md" and h["section"] == "Escenario 3"
                            for h in data["2-testing-md"]), data)
        self.assertTrue(any(h["file"] == "docs/bugs/137-jornada/BUG.md" and h["section"] == "Reproducción"
                            for h in data["4-bug-docs"]), data)
        # route-only mentions are noise; docs about other routes are skipped even if they share the text
        self.assertFalse(any(h["file"] == "docs/bugs/138-ruido/BUG.md" for h in data["4-bug-docs"]), data)
        self.assertFalse(any(h["file"] == "docs/prds/030-otra/TESTING.md" for h in data["2-testing-md"]), data)

    def test_evidence_lists_tests_that_already_carry_the_id(self):
        code, out, _ = self.repo.run("evidence", "--case", "MET-PER-001", "--no-gh", "--json")
        data = json.loads(out)["candidates"]
        self.assertEqual(data["0-tests-with-id"][0]["file"], "e2e/metricas-casos.spec.ts")

    def test_grouped_ids_in_test_names(self):
        self.repo.write("e2e/grupo.spec.ts", 'test("MET-PER-002/003 · dos casos", () => {});\n')
        found = tt.ids_in_tests(tt.load_ctx(self.repo.root), ["e2e/grupo.spec.ts"])
        self.assertIn("MET-PER-002", found)
        self.assertIn("MET-PER-003", found)

    def test_check_warns_when_test_carries_id_but_coverage_says_none(self):
        self.repo.write("e2e/extra.spec.ts", 'test("MET-PER-003 · ya cubierto", () => {});\n')
        code, out, _ = self.repo.run("check", "--all")
        self.assertIn("a test already carries their ID", out)
        self.assertIn("MET-PER-003", out)

    def test_evidence_unknown_case(self):
        code, _, err = self.repo.run("evidence", "--case", "MET-XXX-001", "--no-gh")
        self.assertEqual(code, 2)
        self.assertIn("not found", err)

    def test_coverage_lists_tests_to_create_by_priority(self):
        code, out, _ = self.repo.run("coverage", "--all", "--json")
        data = {d["prefix"]: d for d in json.loads(out)}
        self.assertEqual(data["MET"]["toFormalize"], ["MET-PER-002"])
        self.assertEqual(data["MET"]["noEvidence"], ["MET-PER-003"])

    def test_next_id(self):
        code, out, err = self.repo.run("next-id", "MET-PER")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "MET-PER-004")
        self.assertIn("docs/prds/052-metricas/TEST-CASES.md", err)
        code, out, err = self.repo.run("next-id", "NEW-ACC")
        self.assertEqual(out.strip(), "NEW-ACC-001")
        self.assertIn("new prefix", err)


class CommandsDetectTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.cleanup()

    def test_resolve_ok_command_with_ids(self):
        code, out, _ = self.repo.run("commands", "--role", "e2e_single", "--ids", "MET-PER-001|MET-PER-002")
        self.assertEqual(code, 0)
        self.assertIn('pnpm exec playwright test -g "MET-PER-001|MET-PER-002"', out)

    def test_before_is_printed(self):
        code, out, _ = self.repo.run("commands", "--role", "e2e")
        self.assertIn("# before: pnpm e2e:db", out)

    def test_pending_command_exit_3_never_green(self):
        code, _, err = self.repo.run("commands", "--role", "coverage")
        self.assertEqual(code, 3)
        self.assertIn("never report it as green", err)

    def test_not_applicable_exit_4(self):
        code, _, err = self.repo.run("commands", "--role", "mutation")
        self.assertEqual(code, 4)
        self.assertIn("no mutation testing", err)

    def test_undeclared_role_asks(self):
        self.repo.write(".ways/testing.yaml", "commands:\n  verify: { run: make check, status: ok }\n")
        code, _, err = self.repo.run("commands", "--role", "e2e")
        self.assertEqual(code, 3)
        self.assertIn("ask the person", err)

    def test_detect_repo_without_scripts_marks_everything_pending(self):
        r = Repo(config=None)
        try:
            r.write("README.md", "# Nada\n")
            code, out, _ = r.run("detect")
            self.assertEqual(code, 0)
            self.assertIn("dod: NOT FOUND", out)
            for role in tt.ROLES:
                self.assertRegex(out, rf"{role}:\s+\{{ status: pendiente \}}")
        finally:
            r.cleanup()

    def test_detect_node_repo_proposes_verify_script(self):
        r = Repo(config=None)
        try:
            r.write("package.json", json.dumps({"scripts": {"lint": "eslint", "test": "vitest run",
                                                            "typecheck": "tsc --noEmit", "test:e2e": "playwright test"}}))
            r.write("pnpm-lock.yaml", "")
            r.write("playwright.config.ts", "")
            r.write("CLAUDE.md", "# X\n\n## Definition of Done\n\n- tests\n")
            code, out, _ = r.run("detect")
            self.assertIn("dod: CLAUDE.md#definition-of-done", out)
            self.assertIn("lint:        { run: 'pnpm lint', status: ok }", out)
            self.assertIn('e2e_single:  { run: \'pnpm exec playwright test -g "{ids}"\', status: ok }', out)
            self.assertIn("verify:      { status: pendiente }", out)
            self.assertIn("propose one that chains: pnpm typecheck && pnpm lint && pnpm test", out)
        finally:
            r.cleanup()


if __name__ == "__main__":
    unittest.main()
