#!/usr/bin/env python3
"""testing_tools.py — the mechanical half of the incu-way testing skills.

Everything that has one right answer is computed here, so the agent spends its tokens deciding,
not searching. Reads the project's `.ways/testing.yaml` (see templates/testing.template.yaml).

Usage (run from the repo root, or pass --root):
  testing_tools.py check [CATALOG | --all] [--strict] [--verbose]
  testing_tools.py index [--stdout]
  testing_tools.py impact [--routes R,..] [--frs PFX:1,2;PFX2:3] [--files F,..] [--grep TEXT] [--areas A,..] [--json]
  testing_tools.py evidence (--case ID | --routes R,.. | --terms T,..) [--no-gh] [--json]
  testing_tools.py coverage [CATALOG | --all] [--json]
  testing_tools.py next-id PREFIX-AREA
  testing_tools.py commands [--role ROLE] [--ids "ID|ID"]
  testing_tools.py detect

Exit codes: 0 ok · 1 problems found · 2 bad usage or unreadable input ·
            3 (commands --role) the command is pending · 4 (commands --role) not applicable.
Standard library only. PyYAML is used when installed; otherwise a small built-in parser reads
the YAML subset the template uses (block maps, block lists, flow maps/lists, quoted scalars).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import fnmatch
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, OrderedDict
from dataclasses import dataclass, field

# ──────────────────────────────────────────────────────────────────────────────────────────────
# Minimal YAML (fallback when PyYAML is not installed)
# ──────────────────────────────────────────────────────────────────────────────────────────────


def _strip_comment(line: str) -> str:
    out, quote = [], None
    for i, ch in enumerate(line):
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def _scalar(tok: str):
    tok = tok.strip()
    if not tok:
        return None
    if tok[0] == tok[-1] and tok[0] in "'\"" and len(tok) >= 2:
        inner = tok[1:-1]
        return inner.replace("''", "'") if tok[0] == "'" else inner.replace('\\"', '"')
    low = tok.lower()
    if low in ("null", "~"):
        return None
    if low == "true":
        return True
    if low == "false":
        return False
    if re.fullmatch(r"-?\d+", tok):
        return int(tok)
    return tok


def _split_flow(body: str) -> list[str]:
    parts, depth, quote, cur = [], 0, None, []
    for ch in body:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur))
    return parts


def _split_key(item: str):
    quote = None
    for i, ch in enumerate(item):
        if quote:
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
        elif ch == ":" and (i + 1 == len(item) or item[i + 1] in " \t"):
            return item[:i].strip(), item[i + 1 :].strip()
    return None, item


def _flow(tok: str):
    tok = tok.strip()
    if tok.startswith("{") and tok.endswith("}"):
        out = OrderedDict()
        for part in _split_flow(tok[1:-1]):
            k, v = _split_key(part.strip())
            if k is None:
                raise ValueError(f"bad flow map entry: {part!r}")
            out[str(_scalar(k))] = _flow(v)
        return out
    if tok.startswith("[") and tok.endswith("]"):
        return [_flow(p) for p in _split_flow(tok[1:-1])]
    return _scalar(tok)


def mini_yaml(text: str):
    lines = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        clean = _strip_comment(raw)
        if clean.strip():
            lines.append((len(clean) - len(clean.lstrip(" ")), clean.strip()))

    def block(i: int, indent: int):
        if i >= len(lines):
            return None, i
        if lines[i][1].startswith("- ") or lines[i][1] == "-":
            out = []
            while i < len(lines) and lines[i][0] == indent and (lines[i][1].startswith("- ") or lines[i][1] == "-"):
                rest = lines[i][1][1:].strip()
                i += 1
                if not rest:
                    val, i = block(i, lines[i][0]) if i < len(lines) and lines[i][0] > indent else (None, i)
                    out.append(val)
                    continue
                k, v = _split_key(rest) if not rest.startswith(("{", "[", "'", '"')) else (None, rest)
                if k is None:
                    out.append(_flow(rest))
                    continue
                item = OrderedDict()
                item[k] = _flow(v) if v else None
                if not v and i < len(lines) and lines[i][0] > indent + 2:
                    item[k], i = block(i, lines[i][0])
                while i < len(lines) and lines[i][0] == indent + 2 and not lines[i][1].startswith("- "):
                    k2, v2 = _split_key(lines[i][1])
                    i += 1
                    if v2:
                        item[k2] = _flow(v2)
                    elif i < len(lines) and lines[i][0] > indent + 2:
                        item[k2], i = block(i, lines[i][0])
                    else:
                        item[k2] = None
                out.append(item)
            return out, i
        out = OrderedDict()
        while i < len(lines) and lines[i][0] == indent:
            k, v = _split_key(lines[i][1])
            if k is None:
                raise ValueError(f"expected 'key: value', got {lines[i][1]!r}")
            i += 1
            if v:
                out[str(_scalar(k))] = _flow(v)
            elif i < len(lines) and lines[i][0] > indent:
                out[str(_scalar(k))], i = block(i, lines[i][0])
            elif i < len(lines) and lines[i][0] == indent and lines[i][1].startswith("- "):
                out[str(_scalar(k))], i = block(i, indent)
            else:
                out[str(_scalar(k))] = None
        return out, i

    if not lines:
        return {}
    val, _ = block(0, lines[0][0])
    return val


def load_yaml(path: str):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    try:
        import yaml  # type: ignore

        return yaml.safe_load(text) or {}
    except ImportError:
        return mini_yaml(text) or {}


# ──────────────────────────────────────────────────────────────────────────────────────────────
# Vocabulary (catalog.language)
# ──────────────────────────────────────────────────────────────────────────────────────────────

VOCAB = {
    "es": {
        "types": ["Feliz", "Error", "Borde", "Extremo"],
        "priorities": ["Alta", "Media", "Baja"],
        "levels": ["E2E", "Unitario", "Ambos", "Agente", "Manual"],
        "active": "Vigente",
        "modified": "Modificado por",
        "obsolete": "Obsoleto por",
        "replaced": "Reemplazado por",
        "partial": "Parcial:",
        "manual": "Manual previa:",
        "to_formalize": "a formalizar",
        "none": "Sin test · sin evidencia",
        "origin_bug": "Origen: bug",
        "before": "Antes",
        "reason": "Motivo",
        "routes": "Rutas",
        "updated": "Actualizado",
        "index": {
            "title": "Índice de casos de prueba",
            "generated": "Generado por `testing_tools.py index`. No editar a mano: la próxima regeneración lo pisa.",
            "catalogs": "Catálogos",
            "changes": "Cambios entre catálogos",
            "no_changes": "Sin cambios entre catálogos todavía.",
            "no_catalogs": "Todavía no hay catálogos.",
            "cat_cols": ["Prefijo", "Catálogo", "Origen", "Ticket", "Rutas", "FR", "Vigentes", "Modificados",
                         "Obsoletos", "Con test", "Parcial", "A formalizar", "Sin test", "Actualizado"],
            "chg_cols": ["Fecha", "Caso", "Estado nuevo", "Por", "Reemplazado por", "Motivo"],
            "modified": "Modificado",
            "obsolete": "Obsoleto",
            "prd": "PRD",
            "bug": "bug",
        },
    },
    "en": {
        "types": ["Happy", "Error", "Edge", "Extreme"],
        "priorities": ["High", "Medium", "Low"],
        "levels": ["E2E", "Unit", "Both", "Agent", "Manual"],
        "active": "Active",
        "modified": "Modified by",
        "obsolete": "Obsolete by",
        "replaced": "Replaced by",
        "partial": "Partial:",
        "manual": "Prior manual:",
        "to_formalize": "to formalize",
        "none": "No test · no evidence",
        "origin_bug": "Origin: bug",
        "before": "Before",
        "reason": "Reason",
        "routes": "Routes",
        "updated": "Updated",
        "index": {
            "title": "Test case index",
            "generated": "Generated by `testing_tools.py index`. Do not edit by hand: the next regeneration overwrites it.",
            "catalogs": "Catalogs",
            "changes": "Cross-catalog changes",
            "no_changes": "No cross-catalog changes yet.",
            "no_catalogs": "No catalogs yet.",
            "cat_cols": ["Prefix", "Catalog", "Origin", "Ticket", "Routes", "FR", "Active", "Modified",
                         "Obsolete", "With test", "Partial", "To formalize", "No test", "Updated"],
            "chg_cols": ["Date", "Case", "New status", "By", "Replaced by", "Reason"],
            "modified": "Modified",
            "obsolete": "Obsolete",
            "prd": "PRD",
            "bug": "bug",
        },
    },
}

ID_RE = r"[A-Z][A-Z0-9]{1,4}-[A-Z0-9]{2,5}-\d{3}"
DATE_RE = r"\d{2}/\d{2}/\d{4}"
TICKET_RE = r"[A-Za-z][A-Za-z0-9_]*-\d+|#\d+|bug [\w-]+"
COMMAND_STATUSES = {"ok": "ok", "pendiente": "pending", "pending": "pending", "no aplica": "n/a", "n/a": "n/a"}
ROLES = ["verify", "typecheck", "lint", "unit", "e2e", "e2e_single", "mutation", "coverage", "script"]

DEFAULT_CONFIG = {
    "docs": {
        "prds": "docs/prds/{slug}",
        "bugs": "docs/bugs/{id}-{slug}",
        "index": "docs/testing/INDEX.md",
        "playbook": "docs/testing/e2e-playbook.md",
    },
    "e2e": {"dir": "e2e"},
    "tests": {"globs": ["**/*.test.*", "**/*.spec.*", "**/test_*.py", "**/*_test.go"]},
    "catalog": {"language": "es"},
}

SKIP_DIRS = {"node_modules", ".git", ".next", "dist", "build", "coverage", ".worktrees", "playwright-report",
             "test-results", ".venv", "venv", "__pycache__", ".turbo", "vendor", ".claude", ".agents"}


# ──────────────────────────────────────────────────────────────────────────────────────────────
# Config
# ──────────────────────────────────────────────────────────────────────────────────────────────


def merge(base, over):
    if not isinstance(base, dict) or not isinstance(over, dict):
        return over if over is not None else base
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(base.get(k), v) if k in base else v
    return out


@dataclass
class Ctx:
    root: str
    cfg: dict
    cfg_path: str | None
    lang: str
    v: dict

    def path(self, rel: str) -> str:
        return os.path.join(self.root, rel)

    def rel(self, p: str) -> str:
        return os.path.relpath(p, self.root)

    def inside(self, p: str) -> str:
        """Repo-relative path of a user-supplied path; refuses anything outside the repo root."""
        real = os.path.realpath(p if os.path.isabs(p) else os.path.join(os.getcwd(), p))
        root = os.path.realpath(self.root)
        if os.path.commonpath([real, root]) != root:
            die(f"{p} is outside the repo root {self.root}")
        return os.path.relpath(real, root)


def load_ctx(root: str, require: bool = True) -> Ctx:
    root = os.path.abspath(root)
    cfg_path = os.path.join(root, ".ways", "testing.yaml")
    if os.path.exists(cfg_path):
        try:
            cfg = merge(DEFAULT_CONFIG, load_yaml(cfg_path))
        except Exception as err:  # noqa: BLE001
            die(f"cannot parse .ways/testing.yaml: {err}")
    elif require:
        die(".ways/testing.yaml not found. Run the incu-way-init skill (or copy the skill's "
            "templates/testing.template.yaml) and fill it before using the testing skills.")
    else:
        cfg, cfg_path = merge(DEFAULT_CONFIG, {}), None
    lang = str((cfg.get("catalog") or {}).get("language") or "es")
    if lang not in VOCAB:
        die(f"catalog.language '{lang}' is not supported (use one of: {', '.join(VOCAB)})")
    return Ctx(root, cfg, cfg_path, lang, VOCAB[lang])


def split_list(value) -> list[str]:
    """--files a.ts b.ts  or  --files a.ts,b.ts  (both work)."""
    if not value:
        return []
    items = value if isinstance(value, list) else [value]
    return [x.strip() for item in items for x in str(item).split(",") if x.strip()]


def die(msg: str, code: int = 2):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def pattern_glob(pattern: str) -> str:
    """docs/prds/{slug} -> docs/prds/*"""
    return re.sub(r"\{[^}]+\}", "*", pattern).replace("**", "*")


# ──────────────────────────────────────────────────────────────────────────────────────────────
# Catalog model + parser
# ──────────────────────────────────────────────────────────────────────────────────────────────


@dataclass
class Case:
    id: str
    title: str
    type: str
    priority: str
    role: str
    fr: str
    level: str
    coverage: str
    status: str | None  # None => column missing (legacy catalog)
    line: int
    gherkin: str = ""

    @property
    def prefix(self) -> str:
        return self.id.split("-")[0]

    @property
    def area(self) -> str:
        return self.id.split("-")[1]


@dataclass
class Catalog:
    path: str  # relative to root
    origin: str  # prd | bug
    title: str = ""
    ticket: str = "—"
    routes: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    updated: str = "—"
    cases: list[Case] = field(default_factory=list)
    gherkin_ids: list[str] = field(default_factory=list)
    sections: set[str] = field(default_factory=set)
    bugs: set[str] = field(default_factory=set)
    questions: set[str] = field(default_factory=set)
    cross_refs: list[tuple[int, str, str]] = field(default_factory=list)  # (line, folder-number, ref)
    errors: list[str] = field(default_factory=list)
    text: str = ""

    @property
    def prefixes(self) -> list[str]:
        return [p for p, _ in Counter(c.prefix for c in self.cases).most_common()]

    @property
    def prefix(self) -> str:
        return self.prefixes[0] if self.prefixes else "—"

    @property
    def folder(self) -> str:
        return os.path.basename(os.path.dirname(self.path))

    @property
    def number(self) -> str | None:
        m = re.match(r"(\d+)", self.folder)
        return m.group(1) if m else None


def split_row(line: str) -> list[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    cells, cur, tick = [], [], False
    for i, ch in enumerate(body):
        if ch == "`":
            tick = not tick
        if ch == "|" and not tick and (i == 0 or body[i - 1] != "\\"):
            cells.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    cells.append("".join(cur).strip())
    return cells


def section_of(lines: list[str]) -> list[str | None]:
    out, cur = [], None
    for ln in lines:
        m = re.match(r"^## (\d+)\.", ln)
        if m:
            cur = m.group(1)
        out.append(cur)
    return out


def parse_catalog(ctx: Ctx, path: str, origin: str) -> Catalog:
    rel = ctx.rel(path) if os.path.isabs(path) else path
    cat = Catalog(path=rel, origin=origin)
    full = os.path.realpath(ctx.path(rel))
    if os.path.commonpath([full, os.path.realpath(ctx.root)]) != os.path.realpath(ctx.root):
        cat.errors.append("path is outside the repo root")
        return cat
    try:
        with open(full, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as err:
        cat.errors.append(f"cannot read: {err}")
        return cat
    cat.text = text
    lines = text.splitlines()
    secs = section_of(lines)
    v = ctx.v

    for ln in lines:
        if ln.startswith("# "):
            cat.title = ln[2:].strip()
            m = re.search(r"\(([A-Z][A-Z0-9]+-\d+)\)", cat.title)
            if m:
                cat.ticket = m.group(1)
            break
    if origin == "bug" and cat.ticket == "—":
        cat.ticket = f"bug {cat.folder}"

    for i, ln in enumerate(lines):
        if secs[i] is not None and secs[i] != "1":
            break
        m = re.match(rf"^\s*(?:[-*]\s*)?\*\*{re.escape(v['routes'])}:\*\*\s*(.+)$", ln)
        if m:
            cat.routes = [r.strip(" `") for r in re.split(r",\s*", m.group(1)) if r.strip(" `")]
        m = re.match(rf"^\s*(?:[-*]\s*)?\*\*{re.escape(v['updated'])}:\*\*\s*({DATE_RE})", ln)
        if m:
            cat.updated = m.group(1)
        if secs[i] == "1":
            for tok in re.findall(r"`([^`\s]+)`", ln):
                if "/" in tok or re.search(r"\.\w{1,5}$", tok):
                    cat.sources.append(tok)
    if not cat.routes:
        scope = "\n".join(l for l, s in zip(lines, secs) if s == "1")
        cat.routes = sorted({r for r in re.findall(r"`(/[\w\-/\[\]]*)`", scope) if len(r) > 1})

    for sec in set(s for s in secs if s):
        cat.sections.add(sec)

    in_gherkin = False
    block: list[str] = []
    block_id = None
    by_id: dict[str, Case] = {}
    for i, ln in enumerate(lines, start=1):
        sec = secs[i - 1]
        if ln.strip().startswith("```gherkin"):
            in_gherkin, block, block_id = True, [], None
            continue
        if in_gherkin:
            if ln.strip().startswith("```"):
                in_gherkin = False
                if block_id:
                    cat.gherkin_ids.append(block_id)
                    if block_id in by_id:
                        by_id[block_id].gherkin = "\n".join(block)
                    else:
                        by_id.setdefault("__pending__" + block_id, Case(block_id, "", "", "", "", "", "", "", None, i))
                        by_id["__pending__" + block_id].gherkin = "\n".join(block)
                continue
            if block_id is None:
                m = re.match(rf"^\s*#\s*({ID_RE})\b", ln)
                if m:
                    block_id = m.group(1)
            block.append(ln)
            continue
        if sec == "2" and re.match(rf"^\|\s*{ID_RE}\s*\|", ln):
            cells = split_row(ln)
            if len(cells) < 8:
                continue
            status = cells[8] if len(cells) >= 9 else None
            case = Case(cells[0], cells[1], cells[2], cells[3], cells[4], cells[5], cells[6], cells[7], status, i)
            cat.cases.append(case)
            by_id[case.id] = case
            continue
        if sec == "6":
            m = re.match(r"^\|\s*(B\d+)\s*\|", ln)
            if m:
                cat.bugs.add(m.group(1))
        if sec == "5":
            m = re.match(r"^\|\s*(?:\*\*[^*]*\*\*\s*)?(Q-\d+)\s*\|", ln)
            if m:
                cat.questions.add(m.group(1))
        for num, ref in re.findall(r"\b(\d{3}) (B\d+|Q-\d+)\b", ln):
            cat.cross_refs.append((i, num, ref))
    # gherkin blocks that appeared before their index row (unusual) — attach anyway
    for key in [k for k in by_id if k.startswith("__pending__")]:
        real = key[len("__pending__"):]
        if real in by_id:
            by_id[real].gherkin = by_id[key].gherkin
    return cat


def find_catalogs(ctx: Ctx) -> list[Catalog]:
    out = []
    docs = ctx.cfg.get("docs") or {}
    for key, origin in (("prds", "prd"), ("bugs", "bug")):
        pat = docs.get(key)
        if not pat:
            continue
        for p in sorted(glob.glob(os.path.join(ctx.root, pattern_glob(pat), "TEST-CASES.md"))):
            out.append(parse_catalog(ctx, p, origin))
    return out


# ──────────────────────────────────────────────────────────────────────────────────────────────
# Status / coverage classification
# ──────────────────────────────────────────────────────────────────────────────────────────────


@dataclass
class Status:
    kind: str  # active | modified | obsolete | invalid | missing
    ticket: str = ""
    date: str = ""
    replaced_by: str = ""


def parse_status(ctx: Ctx, raw: str | None) -> Status:
    v = ctx.v
    if raw is None:
        return Status("missing")
    s = raw.strip()
    if s == v["active"]:
        return Status("active")
    for kind in ("modified", "obsolete"):
        m = re.match(rf"^{re.escape(v[kind])}\s+({TICKET_RE})\s+\(({DATE_RE})\)(.*)$", s)
        if m:
            rest = m.group(3)
            rm = re.search(rf"{re.escape(v['replaced'])}\s+({ID_RE})", rest) or re.search(rf"→\s*({ID_RE})", rest)
            return Status(kind, m.group(1), m.group(2), rm.group(1) if rm else "")
    return Status("invalid")


def coverage_kind(ctx: Ctx, raw: str) -> str:
    v = ctx.v
    s = raw.strip()
    if s in ("", "—", "-", "–"):
        return "empty"
    if s == v["none"]:
        return "none"
    if s.startswith(v["manual"]):
        return "manual"
    if s.startswith(v["partial"]):
        return "partial"
    return "test"


def reason_for(ctx: Ctx, case: Case) -> str:
    v = ctx.v
    reason, before = "", ""
    for ln in case.gherkin.splitlines():
        m = re.match(rf"^\s*#\s*{re.escape(v['reason'])}(?:\s*\([^)]*\))?:\s*(.+)$", ln)
        if m:
            reason = m.group(1).strip()
        m = re.match(rf"^\s*#\s*{re.escape(v['before'])}(?:\s*\([^)]*\))?:\s*(.+)$", ln)
        if m and not before:
            before = m.group(1).strip()
    return reason or before or "—"


# ──────────────────────────────────────────────────────────────────────────────────────────────
# Test discovery (IDs present in test names)
# ──────────────────────────────────────────────────────────────────────────────────────────────

TEST_CALL_RE = re.compile(r"\b(?:test|it|describe|scenario|def test_\w*|func Test\w*)\b")


def iter_files(root: str, patterns: list[str]):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            rel = os.path.relpath(os.path.join(dirpath, fn), root)
            if any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(fn, p.split("/")[-1]) for p in patterns):
                yield rel


def test_files(ctx: Ctx) -> list[str]:
    pats = list((ctx.cfg.get("tests") or {}).get("globs") or [])
    e2e_dir = (ctx.cfg.get("e2e") or {}).get("dir")
    files = set(iter_files(ctx.root, pats))
    if e2e_dir and os.path.isdir(ctx.path(e2e_dir)):
        for rel in iter_files(ctx.path(e2e_dir), ["*.ts", "*.tsx", "*.js", "*.mjs", "*.py", "*.go", "*.rb", "*.java", "*.cs"]):
            files.add(os.path.join(e2e_dir, rel))
    return sorted(files)


def ids_in_tests(ctx: Ctx, files: list[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for rel in files:
        try:
            with open(ctx.path(rel), encoding="utf-8", errors="replace") as fh:
                for n, ln in enumerate(fh, start=1):
                    if not TEST_CALL_RE.search(ln):
                        continue
                    for m in re.finditer(rf"\b({ID_RE})((?:/\d{{3}})*)", ln):
                        tid = m.group(1)
                        base = tid.rsplit("-", 1)[0]
                        group = [tid] + [f"{base}-{x}" for x in re.findall(r"\d{3}", m.group(2))]
                        for gid in group:
                            found.setdefault(gid, []).append(f"{rel}:{n}")
        except OSError:
            continue
    return found


def in_dir(rel: str, d: str | None) -> bool:
    return bool(d) and (rel == d or rel.startswith(d.rstrip("/") + "/"))


# ──────────────────────────────────────────────────────────────────────────────────────────────
# check
# ──────────────────────────────────────────────────────────────────────────────────────────────

SECTIONS = ["1", "2", "3", "4", "5", "6", "7"]


def check_structure(ctx: Ctx, cat: Catalog) -> tuple[list[str], list[str]]:
    errors, warns = list(cat.errors), []
    v = ctx.v
    for s in SECTIONS:
        if s not in cat.sections:
            errors.append(f"missing section '## {s}. …'")
    if not cat.cases:
        errors.append("no cases in the index table (section 2)")
    ids = [c.id for c in cat.cases]
    dupes = sorted(i for i, n in Counter(ids).items() if n > 1)
    if dupes:
        errors.append(f"duplicated IDs in the index: {', '.join(dupes)}")
    if len(cat.prefixes) > 1:
        errors.append(f"more than one ID prefix in one catalog: {', '.join(cat.prefixes)}")
    missing_scn = sorted(set(ids) - set(cat.gherkin_ids))
    missing_idx = sorted(set(cat.gherkin_ids) - set(ids))
    if missing_scn:
        errors.append(f"in the index without a Gherkin scenario: {', '.join(missing_scn)}")
    if missing_idx:
        errors.append(f"Gherkin scenario without an index row: {', '.join(missing_idx)}")
    legacy = [c.id for c in cat.cases if c.status is None]
    if legacy:
        errors.append(f"{len(legacy)} rows without the status column (9th column) — migrate: add "
                      f"'{v['active']}' to every row")
    empty_cov = []
    known = set(ids)
    for c in cat.cases:
        if c.type not in v["types"]:
            errors.append(f"{c.id}: invalid type '{c.type}' (use {', '.join(v['types'])})")
        if c.priority not in v["priorities"]:
            errors.append(f"{c.id}: invalid priority '{c.priority}' (use {', '.join(v['priorities'])})")
        if c.level not in v["levels"]:
            warns.append(f"{c.id}: unexpected level '{c.level}' (expected {', '.join(v['levels'])})")
        st = parse_status(ctx, c.status)
        if st.kind == "invalid":
            errors.append(f"{c.id}: invalid status '{c.status}' (use '{v['active']}', "
                          f"'{v['modified']} TICKET (dd/mm/aaaa)' or '{v['obsolete']} TICKET (dd/mm/aaaa)')")
        if st.kind == "obsolete" and st.replaced_by and st.replaced_by not in known:
            warns.append(f"{c.id}: replaced by {st.replaced_by}, which is not in this catalog (checked across catalogs with --all)")
        if st.kind in ("modified", "obsolete"):
            first = c.gherkin.splitlines()[0] if c.gherkin else ""
            if v[st.kind] not in first:
                warns.append(f"{c.id}: status is '{c.status}' but the Gherkin first line does not repeat it")
        kind = coverage_kind(ctx, c.coverage)
        if kind == "empty":
            empty_cov.append(c.id)
        elif kind == "manual":
            src = c.coverage[len(v["manual"]):]
            src = src.split("·")[0].strip()
            if not src:
                errors.append(f"{c.id}: '{v['manual']}' without a source")
            if v["to_formalize"] not in c.coverage:
                errors.append(f"{c.id}: '{v['manual']}' must end with '· {v['to_formalize']}'")
    if empty_cov:
        errors.append(f"{len(empty_cov)} cases with empty coverage ('—'): use '{v['none']}' or "
                      f"'{v['manual']} {{source}} · {v['to_formalize']}' — e.g. {', '.join(empty_cov[:5])}")
    return errors, warns


def check_links(ctx: Ctx, cat: Catalog, tests: dict[str, list[str]]) -> tuple[list[str], list[str]]:
    """A case that cites a test (file › name) must have that test carrying its ID."""
    errors, warns = [], []
    unlinked = []
    for c in cat.cases:
        if coverage_kind(ctx, c.coverage) != "test":
            continue
        st = parse_status(ctx, c.status)
        if st.kind == "obsolete":
            continue
        m = re.match(r"^`?([\w./()\[\]@-]+\.\w+)`?\s*›", c.coverage)
        if m:
            f = m.group(1)
            if not os.path.exists(ctx.path(f)):
                errors.append(f"{c.id}: cites {f}, which does not exist")
                continue
        if c.id not in tests:
            unlinked.append(c.id)
    stale = [f"{c.id} ({tests[c.id][0]})" for c in cat.cases
             if c.id in tests and coverage_kind(ctx, c.coverage) in ("none", "empty", "manual")
             and parse_status(ctx, c.status).kind != "obsolete"]
    if stale:
        warns.append(f"{len(stale)} cases say they have no automated test, but a test already carries their ID "
                     f"— update «Cobertura actual»: {', '.join(stale[:8])}{' …' if len(stale) > 8 else ''}")
    if unlinked:
        warns.append(f"{len(unlinked)} cases cite a test that does not carry the case ID in its name "
                     f"(add the ID to the test name): {', '.join(unlinked[:8])}{' …' if len(unlinked) > 8 else ''}")
    return errors, warns


def cmd_check(ctx: Ctx, args) -> int:
    all_errors: list[str] = []
    all_warns: list[str] = []
    cats = find_catalogs(ctx)
    if args.all:
        targets = cats
    else:
        if not args.catalog:
            die("pass a catalog path or --all")
        rel = ctx.inside(args.catalog)
        origin = "bug" if "/bugs/" in f"/{rel}" else "prd"
        targets = [next((c for c in cats if c.path == rel), None) or parse_catalog(ctx, rel, origin)]

    files = test_files(ctx)
    tests = ids_in_tests(ctx, files)
    for cat in targets:
        errs, warns = check_structure(ctx, cat)
        e2, w2 = check_links(ctx, cat, tests)
        errs += e2
        warns += w2
        cov = Counter(coverage_kind(ctx, c.coverage) for c in cat.cases)
        st = Counter(parse_status(ctx, c.status).kind for c in cat.cases)
        print(f"{cat.path} [{cat.prefix}] cases {len(cat.cases)} · scenarios {len(cat.gherkin_ids)} · "
              f"status active {st['active']} modified {st['modified']} obsolete {st['obsolete']} · "
              f"with test {cov['test']} partial {cov['partial']} to formalize {cov['manual']} "
              f"no test {cov['none']}" + (f" empty {cov['empty']}" if cov["empty"] else ""))
        t = Counter(c.type for c in cat.cases)
        p = Counter(c.priority for c in cat.cases)
        print("  by type: " + ", ".join(f"{k} {t[k]}" for k in ctx.v["types"]) +
              " · by priority: " + ", ".join(f"{k} {p[k]}" for k in ctx.v["priorities"]))
        all_errors += [f"{cat.path}: {e}" for e in errs]
        all_warns += [f"{cat.path}: {w}" for w in warns]

    if args.all:
        e, w = check_cross(ctx, cats, tests)
        all_errors += e
        all_warns += w
        e, w = check_config(ctx)
        all_errors += e
        all_warns += w

    if args.strict:
        all_errors += all_warns
        all_warns = []
    if all_warns:
        print("\nWarnings:")
        for w in all_warns[: (None if args.verbose else 25)]:
            print(f"- {w}")
        if not args.verbose and len(all_warns) > 25:
            print(f"- … {len(all_warns) - 25} more (use --verbose)")
    if all_errors:
        print("\nErrors:")
        for e in all_errors:
            print(f"- {e}")
        return 1
    print("\nOK" + (" (structure + cross-catalog + index + tests)" if args.all else " (structure)"))
    return 0


def check_cross(ctx: Ctx, cats: list[Catalog], tests: dict[str, list[str]]) -> tuple[list[str], list[str]]:
    errors, warns = [], []
    owners: dict[str, list[str]] = {}
    for cat in cats:
        for p in set(cat.prefixes):
            owners.setdefault(p, []).append(cat.path)
    for p, paths in owners.items():
        if len(paths) > 1:
            errors.append(f"prefix {p} is used by more than one catalog: {', '.join(paths)}")
    all_cases = {c.id: (cat, c) for cat in cats for c in cat.cases}
    for cat in cats:
        for c in cat.cases:
            st = parse_status(ctx, c.status)
            if st.kind == "obsolete" and st.replaced_by and st.replaced_by not in all_cases:
                errors.append(f"{c.id}: replaced by {st.replaced_by}, which does not exist in any catalog")
    # IDs in test names
    e2e_dir = (ctx.cfg.get("e2e") or {}).get("dir")
    for tid, locs in sorted(tests.items()):
        if tid.split("-")[0] not in owners:
            continue  # not a catalog prefix: some other identifier
        if tid not in all_cases:
            errors.append(f"test {locs[0]} names {tid}, which is not in any catalog")
            continue
        cat, c = all_cases[tid]
        if parse_status(ctx, c.status).kind == "obsolete":
            errors.append(f"test {locs[0]} names {tid}, which is obsolete — delete the test or rename it to the replacing ID")
    unknown_prefix = sorted({tid for tid, locs in tests.items() if tid.split("-")[0] not in owners
                             and any(in_dir(l.split(":")[0], e2e_dir) for l in locs)})
    if unknown_prefix:
        warns.append(f"E2E test names carry IDs with no catalog prefix: {', '.join(unknown_prefix[:8])}")
    # cross-catalog references like "052 B1" / "052 Q-16"
    by_number = {cat.number: cat for cat in cats if cat.number}
    for cat in cats:
        for line, num, ref in cat.cross_refs:
            target = by_number.get(num)
            if target is None or target is cat:
                continue
            pool = target.bugs if ref.startswith("B") else target.questions
            if ref not in pool:
                errors.append(f"{cat.path}:{line}: references {num} {ref}, which does not exist in {target.path}")
    # index freshness
    idx_rel = (ctx.cfg.get("docs") or {}).get("index")
    if idx_rel:
        expected = render_index(ctx, cats)
        if not os.path.exists(ctx.path(idx_rel)):
            errors.append(f"{idx_rel} does not exist — run `testing_tools.py index`")
        else:
            with open(ctx.path(idx_rel), encoding="utf-8") as fh:
                current = fh.read()
            if current != expected:
                errors.append(f"{idx_rel} is out of date or was edited by hand — run `testing_tools.py index`")
            listed = set(re.findall(r"\|\s*[A-Z0-9—]+\s*\|\s*([^|\s]+/TEST-CASES\.md)\s*\|", current))
            for path in listed:
                if not os.path.exists(ctx.path(path)):
                    errors.append(f"{idx_rel} lists {path}, which does not exist")
            for cat in cats:
                if cat.path not in listed:
                    errors.append(f"{cat.path} is not listed in {idx_rel}")
    return errors, warns


def check_config(ctx: Ctx) -> tuple[list[str], list[str]]:
    errors, warns = [], []
    if not ctx.cfg_path:
        return errors, warns
    cmds = ctx.cfg.get("commands") or {}
    for role in ROLES:
        if role not in cmds:
            warns.append(f".ways/testing.yaml: commands.{role} is not declared (declare it, even as pending / n/a)")
            continue
        c = cmds[role] or {}
        status = str(c.get("status", "")).strip().lower()
        if status not in COMMAND_STATUSES:
            errors.append(f".ways/testing.yaml: commands.{role}.status '{c.get('status')}' must be ok | pendiente | no aplica")
        elif COMMAND_STATUSES[status] == "ok" and not c.get("run"):
            errors.append(f".ways/testing.yaml: commands.{role} is ok but has no 'run'")
        elif COMMAND_STATUSES[status] == "n/a" and not c.get("reason"):
            warns.append(f".ways/testing.yaml: commands.{role} is 'no aplica' without a 'reason'")
    if "e2e_single" in cmds and COMMAND_STATUSES.get(str((cmds["e2e_single"] or {}).get("status", "")).lower()) == "ok":
        if "{ids}" not in str(cmds["e2e_single"].get("run", "")):
            errors.append(".ways/testing.yaml: commands.e2e_single.run must contain the {ids} placeholder")
    if not ctx.cfg.get("dod"):
        warns.append(".ways/testing.yaml: 'dod' is empty — point it at the repo's Definition of Done")

    def todos(node, path):
        if isinstance(node, dict):
            for k, val in node.items():
                yield from todos(val, f"{path}.{k}" if path else str(k))
        elif isinstance(node, list):
            for i, val in enumerate(node):
                yield from todos(val, f"{path}[{i}]")
        elif isinstance(node, str) and "[TODO" in node:
            yield path

    left = list(todos(ctx.cfg, ""))
    if left:
        warns.append(f".ways/testing.yaml: still has template placeholders — ask the person and fill: {', '.join(left)}")
    return errors, warns


# ──────────────────────────────────────────────────────────────────────────────────────────────
# index
# ──────────────────────────────────────────────────────────────────────────────────────────────


def fr_range(cat: Catalog) -> str:
    nums = set()
    for c in cat.cases:
        for a, b in re.findall(r"(\d+)\s*[–-]\s*(\d+)", c.fr):
            nums.update(range(int(a), int(b) + 1))
        for n in re.findall(r"\b(\d+)\b", re.sub(r"\d+\s*[–-]\s*\d+", "", c.fr)):
            nums.add(int(n))
    if not nums:
        return "—"
    return f"{min(nums)}–{max(nums)}" if len(nums) > 1 else str(min(nums))


def md_row(cells) -> str:
    return "| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |"


def render_index(ctx: Ctx, cats: list[Catalog]) -> str:
    iv = ctx.v["index"]
    out = [f"# {iv['title']}", "", f"> {iv['generated']}", "", f"## {iv['catalogs']}", ""]
    if cats:
        out.append(md_row(iv["cat_cols"]))
        out.append(md_row(["---"] * len(iv["cat_cols"])))
        for cat in sorted(cats, key=lambda c: c.path):
            st = Counter(parse_status(ctx, c.status).kind for c in cat.cases)
            cov = Counter(coverage_kind(ctx, c.coverage) for c in cat.cases)
            updated = cat.updated
            out.append(md_row([
                cat.prefix, cat.path, iv["prd"] if cat.origin == "prd" else iv["bug"], cat.ticket,
                ", ".join(cat.routes) or "—", fr_range(cat),
                st["active"] + st["missing"], st["modified"], st["obsolete"],
                cov["test"], cov["partial"], cov["manual"], cov["none"] + cov["empty"], updated,
            ]))
    else:
        out.append(iv["no_catalogs"])
    out += ["", f"## {iv['changes']}", ""]
    changes = []
    for cat in cats:
        for c in cat.cases:
            st = parse_status(ctx, c.status)
            if st.kind in ("modified", "obsolete"):
                d, m, y = st.date.split("/")
                changes.append(((y, m, d), c.id, [st.date, c.id, iv[st.kind], st.ticket, st.replaced_by or "—",
                                                  reason_for(ctx, c)]))
    if changes:
        out.append(md_row(iv["chg_cols"]))
        out.append(md_row(["---"] * len(iv["chg_cols"])))
        for _, _, row in sorted(changes, key=lambda x: (x[0], x[1]), reverse=True):
            out.append(md_row(row))
    else:
        out.append(iv["no_changes"])
    return "\n".join(out) + "\n"


def cmd_index(ctx: Ctx, args) -> int:
    cats = find_catalogs(ctx)
    text = render_index(ctx, cats)
    if args.stdout:
        sys.stdout.write(text)
        return 0
    idx_rel = (ctx.cfg.get("docs") or {}).get("index") or DEFAULT_CONFIG["docs"]["index"]
    os.makedirs(os.path.dirname(ctx.path(idx_rel)) or ".", exist_ok=True)
    with open(ctx.path(idx_rel), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"wrote {idx_rel}: {len(cats)} catalogs, {sum(len(c.cases) for c in cats)} cases")
    return 0


# ──────────────────────────────────────────────────────────────────────────────────────────────
# impact
# ──────────────────────────────────────────────────────────────────────────────────────────────


def route_match(a: str, b: str) -> bool:
    a, b = a.rstrip("/") or "/", b.rstrip("/") or "/"
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def fr_numbers(fr: str) -> set[int]:
    nums = set()
    for a, b in re.findall(r"(\d+)\s*[–-]\s*(\d+)", fr):
        nums.update(range(int(a), int(b) + 1))
    for n in re.findall(r"\b(\d+)\b", re.sub(r"\d+\s*[–-]\s*\d+", "", fr)):
        nums.add(int(n))
    return nums


def parse_frs(spec: str | None) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    if not spec:
        return out
    for part in spec.split(";"):
        if ":" not in part:
            die(f"--frs expects PREFIX:1,2-4;PREFIX2:5 — got '{part}'")
        pfx, nums = part.split(":", 1)
        out[pfx.strip()] = fr_numbers(nums)
    return out


def cmd_impact(ctx: Ctx, args) -> int:
    cats = find_catalogs(ctx)
    routes = split_list(args.routes)
    files = split_list(args.files)
    frs = parse_frs(args.frs)
    areas = {a.upper() for a in split_list(args.areas)}
    grep = None
    if args.grep:
        try:
            grep = re.compile(args.grep, re.I)
        except re.error:
            grep = re.compile(re.escape(args.grep), re.I)
    if not (routes or files or frs or grep):
        die("pass at least one of --routes, --files, --frs, --grep")

    result = []
    searched = []
    for cat in cats:
        reasons = []
        if routes and any(route_match(r, cr) for r in routes for cr in cat.routes):
            reasons.append("route")
        if files and any(f == s or f.endswith("/" + s) or s.endswith("/" + f) or os.path.basename(f) == os.path.basename(s)
                         for f in files for s in cat.sources):
            reasons.append("file")
        if cat.prefix in frs:
            reasons.append("fr")
        if grep and grep.search(cat.text):
            reasons.append("text")
        searched.append(cat)
        if not reasons:
            continue
        cases = []
        for c in cat.cases:
            if parse_status(ctx, c.status).kind == "obsolete":
                continue
            if areas and c.area not in areas:
                continue
            hit = []
            if cat.prefix in frs and fr_numbers(c.fr) & frs[cat.prefix]:
                hit.append("fr")
            blob = f"{c.title}\n{c.gherkin}\n{c.coverage}".lower()
            if files and any(os.path.basename(f).lower() in blob for f in files):
                hit.append("file")
            if grep and grep.search(blob):
                hit.append("text")
            narrowing = bool(frs.get(cat.prefix)) or bool(grep) or bool(files)
            if routes and not narrowing and any(r.lower() in blob for r in routes):
                hit.append("route")
            if hit or (not narrowing):
                cases.append((c, hit))
        result.append((cat, reasons, cases))

    if args.json:
        print(json.dumps([{
            "catalog": cat.path, "prefix": cat.prefix, "ticket": cat.ticket, "matchedBy": reasons,
            "cases": [{"id": c.id, "title": c.title, "priority": c.priority, "fr": c.fr, "status": c.status,
                       "coverage": c.coverage, "coverageKind": coverage_kind(ctx, c.coverage), "matchedBy": hit}
                      for c, hit in cases]} for cat, reasons, cases in result], ensure_ascii=False, indent=1))
        return 0

    print(f"Searched {len(searched)} catalogs ({', '.join(c.prefix for c in searched) or 'none'}) for "
          + "; ".join(x for x in [f"routes {', '.join(routes)}" if routes else "",
                                   f"files {', '.join(files)}" if files else "",
                                   f"FR {args.frs}" if frs else "", f"text '{args.grep}'" if grep else "",
                                   f"areas {', '.join(sorted(areas))}" if areas else ""] if x))
    if not result:
        print("No catalog covers this. Write «Sin catálogos previos» / «No prior catalogs» in the impact section.")
        return 0
    for cat, reasons, cases in result:
        print(f"\n### {cat.prefix} · {cat.path} ({cat.ticket}) — matched by {', '.join(reasons)}; {len(cases)} cases")
        if len(cases) > args.limit:
            areas_c = Counter(c.area for c, _ in cases)
            print(f"Too many to list ({len(cases)}). Narrow with --areas / --grep / --frs. By area: "
                  + ", ".join(f"{a} {n}" for a, n in areas_c.most_common()))
            continue
        print(md_row(["Caso", "Prioridad", "FR", "Estado", "Cobertura actual", "Coincide por"]))
        print(md_row(["---"] * 6))
        for c, hit in cases:
            print(md_row([f"{c.id} · {c.title}", c.priority, c.fr, c.status or "—", c.coverage,
                          ", ".join(hit) or "catalog"]))
    unmatched = [c.prefix for c in searched if c not in [r[0] for r in result]]
    if unmatched:
        print(f"\nNo impact: {', '.join(unmatched)}")
    return 0


# ──────────────────────────────────────────────────────────────────────────────────────────────
# evidence
# ──────────────────────────────────────────────────────────────────────────────────────────────


def nearest_heading(lines: list[str], idx: int) -> str:
    for j in range(idx, -1, -1):
        if lines[j].startswith("#"):
            return lines[j].lstrip("#").strip()
    return ""


STOPWORDS = {
    # es
    "para", "como", "sobre", "entre", "desde", "hasta", "cuando", "donde", "porque", "aunque", "también",
    "tiene", "tienen", "puede", "pueden", "debe", "deben", "sigue", "sigues", "muestra", "muestran", "queda",
    "quedan", "otra", "otro", "otros", "otras", "mismo", "misma", "cada", "todos", "todas", "esta", "este",
    "estos", "estas", "nunca", "siempre", "solo", "sólo", "pero", "porque", "según", "dado", "entonces",
    "escenario", "esquema", "ejemplos", "persona", "personas", "pantalla", "página", "vista", "ambos",
    "admin", "user", "usuario", "usuarios", "datos", "caso", "casos", "error", "borde", "feliz", "extremo",
    # en
    "about", "after", "before", "should", "would", "could", "there", "their", "which", "while", "where",
    "given", "when", "then", "scenario", "outline", "examples", "screen", "page", "view", "user", "users",
}


def nearest_heading(lines: list[str], idx: int) -> str:
    for j in range(idx, -1, -1):
        if lines[j].startswith("#"):
            return lines[j].lstrip("#").strip()
    return ""


def scored_search(ctx: Ctx, files: list[str], phrases: list[str], keywords: list[str], routes: list[str],
                  limit: int, headings: bool, require_route_in_doc: bool, boost_prefix: str | None = None) -> list[dict]:
    """Lines that share UI texts (phrases) or several title keywords with the case, best first.

    A phrase match weighs 3, a keyword 1, the route on the same line 1. A line needs one phrase or two
    keywords (or, with no phrases/keywords at all, the route itself). Docs that never mention the
    case's routes are skipped when require_route_in_doc is set.
    """
    pl = [p.lower() for p in phrases]
    kl = [k.lower() for k in keywords]
    rl = [r.lower() for r in routes]
    hits = []
    for rel in files:
        try:
            with open(ctx.path(rel), encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        low_text = text.lower()
        if require_route_in_doc and rl and not any(r in low_text for r in rl):
            continue
        lines = text.splitlines()
        for i, ln in enumerate(lines):
            low = ln.lower()
            p = [phrases[j] for j, t in enumerate(pl) if t in low]
            k = [keywords[j] for j, t in enumerate(kl) if re.search(rf"\b{re.escape(t)}", low)]
            r = [routes[j] for j, t in enumerate(rl) if t in low]
            if not (p or len(k) >= 2 or (not pl and not kl and r)):
                continue
            score = 3 * len(p) + len(k) + (1 if r else 0) + (2 if boost_prefix and rel.startswith(boost_prefix) else 0)
            hit = {"file": rel, "line": i + 1, "score": score, "terms": p + k, "text": ln.strip()[:160]}
            if headings:
                hit["section"] = nearest_heading(lines, i)
            hits.append(hit)
    hits.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
    return hits[:limit]


def case_terms(ctx: Ctx, case: Case, cat: Catalog) -> tuple[list[str], list[str]]:
    """UI texts quoted in the scenario (phrases) and significant words of the case title (keywords)."""
    phrases = set()
    for t in re.findall(r"[«\"]([^»\"]{4,60})[»\"]", case.gherkin):
        t = t.strip()
        if re.search(r"<\w+>", t) or t.startswith("/") or t.lower() in STOPWORDS:
            continue
        phrases.add(t)
    words = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{5,}", case.title)
    keywords = [w for w in dict.fromkeys(w.lower() for w in words) if w not in STOPWORDS]
    return sorted(phrases)[:12], keywords[:8]


def cmd_evidence(ctx: Ctx, args) -> int:
    cats = find_catalogs(ctx)
    terms: list[str] = []
    routes: list[str] = split_list(args.routes)
    case_obj = None
    own_dir = None
    keywords: list[str] = []
    if args.case:
        for cat in cats:
            for c in cat.cases:
                if c.id == args.case:
                    case_obj = (cat, c)
        if not case_obj:
            die(f"case {args.case} not found in any catalog")
        cat, c = case_obj
        own_dir = os.path.dirname(cat.path)
        terms, keywords = case_terms(ctx, c, cat)
        routes = routes or cat.routes
    if args.terms:
        terms += split_list(args.terms)
    if not (terms or routes or keywords):
        die("pass --case, --routes or --terms")
    docs = ctx.cfg.get("docs") or {}
    limit = args.limit

    out: dict[str, list] = OrderedDict()
    tfiles = test_files(ctx)
    # 0. tests that already carry the case ID — if any, the case is covered: cite them, stop searching
    if case_obj:
        carried = ids_in_tests(ctx, tfiles).get(case_obj[1].id, [])
        out["0-tests-with-id"] = [{"file": loc.rsplit(":", 1)[0], "line": int(loc.rsplit(":", 1)[1]), "score": 99,
                                   "text": "carries the case ID"} for loc in carried]
    # 1. existing tests without the case ID (UI texts or title words; tests rarely name the route)
    hits = scored_search(ctx, tfiles, terms, keywords, routes if not (terms or keywords) else [],
                         limit * 3, headings=False, require_route_in_doc=False)
    if case_obj:
        hits = [h for h in hits if case_obj[1].id not in h["text"]]
    out["1-tests-without-id"] = hits[:limit]
    # 2. TESTING.md of PRDs (only docs that mention the routes; the case's own PRD first)
    prd_glob = pattern_glob(docs.get("prds", DEFAULT_CONFIG["docs"]["prds"]))
    testing = sorted(ctx.rel(p) for p in glob.glob(os.path.join(ctx.root, prd_glob, "TESTING.md")))
    out["2-testing-md"] = scored_search(ctx, testing, terms, keywords, routes, limit, headings=True,
                                        require_route_in_doc=True, boost_prefix=own_dir)
    # 3. PRs (gh)
    prs = []
    if not args.no_gh and shutil.which("gh"):
        for q in (terms[:2] + routes[:1]) or routes[:3]:
            try:
                res = subprocess.run(["gh", "pr", "list", "--state", "merged", "--search", f"\"{q}\" in:body",
                                      "--json", "number,title,url", "--limit", "5"], cwd=ctx.root,
                                     capture_output=True, text=True, timeout=30)
                if res.returncode == 0:
                    for pr in json.loads(res.stdout or "[]"):
                        if pr not in prs:
                            prs.append(pr)
            except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
                break
    out["3-pull-requests"] = prs
    # 4. bug documents
    bug_glob = pattern_glob(docs.get("bugs", DEFAULT_CONFIG["docs"]["bugs"]))
    bug_docs = sorted(ctx.rel(p) for p in glob.glob(os.path.join(ctx.root, bug_glob, "*.md")))
    out["4-bug-docs"] = scored_search(ctx, bug_docs, terms, keywords, routes, limit, headings=True,
                                      require_route_in_doc=True)
    # 5. local evidence folders (git-ignored: hints only, cite the PR they were attached to)
    ev_pat = str(docs.get("evidence") or "{feature_dir}/evidence")
    ev = []
    for base in (prd_glob, bug_glob):
        for d in sorted(glob.glob(os.path.join(ctx.root, base, ev_pat.replace("{feature_dir}/", "")))):
            if os.path.isdir(d) and os.listdir(d):
                rel = ctx.rel(d)
                if own_dir and rel.startswith(own_dir):
                    continue
                ev.append({"dir": rel, "files": len(os.listdir(d))})
    out["5-local-evidence"] = ev

    if args.json:
        print(json.dumps({"case": args.case, "terms": terms, "keywords": keywords, "routes": routes, "candidates": out},
                         ensure_ascii=False, indent=1))
        return 0
    print(f"Evidence candidates for {args.case or ', '.join(terms + routes)} — UI texts: {', '.join(terms) or '—'}; "
          f"title words: {', '.join(keywords) or '—'}; routes: {', '.join(routes) or '—'}")
    print("Candidates only: read each one and confirm it really covers the case before citing it.\n")
    labels = {"0-tests-with-id": "0. Tests that already carry the case ID (covered: cite them)",
              "1-tests-without-id": "1. Existing tests without the case ID",
              "2-testing-md": "2. TESTING.md of PRDs (this feature's own first)", "3-pull-requests": "3. Merged PRs (gh)",
              "4-bug-docs": "4. Bug documents", "5-local-evidence": "5. Local evidence/ folders (git-ignored: cite the PR)"}
    for key, items in out.items():
        print(f"## {labels[key]}: {len(items)}")
        for it in items:
            if "file" in it:
                sec = f" › {it['section']}" if it.get("section") else ""
                print(f"- [{it['score']}] {it['file']}:{it['line']}{sec} — {it['text']}")
            elif "number" in it:
                print(f"- PR #{it['number']} — {it['title']} ({it['url']})")
            else:
                print(f"- {it['dir']} ({it['files']} files)")
        if key == "3-pull-requests" and (args.no_gh or not shutil.which("gh")):
            print("- (skipped: gh not available or --no-gh)")
    return 0


# ──────────────────────────────────────────────────────────────────────────────────────────────
# coverage / next-id
# ──────────────────────────────────────────────────────────────────────────────────────────────


def cmd_coverage(ctx: Ctx, args) -> int:
    cats = find_catalogs(ctx)
    if args.catalog and not args.all:
        rel = ctx.inside(args.catalog)
        cats = [c for c in cats if c.path == rel] or [parse_catalog(ctx, rel, "bug" if "/bugs/" in f"/{rel}" else "prd")]
    prio_rank = {p: i for i, p in enumerate(ctx.v["priorities"])}
    report = []
    for cat in cats:
        live = [c for c in cat.cases if parse_status(ctx, c.status).kind != "obsolete"]
        cov = Counter(coverage_kind(ctx, c.coverage) for c in live)
        todo_manual = sorted([c for c in live if coverage_kind(ctx, c.coverage) == "manual"],
                             key=lambda c: (prio_rank.get(c.priority, 9), c.id))
        todo_none = sorted([c for c in live if coverage_kind(ctx, c.coverage) in ("none", "empty")],
                           key=lambda c: (prio_rank.get(c.priority, 9), c.id))
        report.append((cat, cov, todo_manual, todo_none, len(live)))
    if args.json:
        print(json.dumps([{"catalog": cat.path, "prefix": cat.prefix, "live": n, "counts": dict(cov),
                           "typeByPriority": dict(Counter(f"{c.type}/{c.priority}" for c in cat.cases
                                                          if parse_status(ctx, c.status).kind != "obsolete")),
                           "toFormalize": [c.id for c in m], "noEvidence": [c.id for c in z]}
                          for cat, cov, m, z, n in report], ensure_ascii=False, indent=1))
        return 0
    for cat, cov, todo_manual, todo_none, n in report:
        pct = round(100 * cov["test"] / n) if n else 0
        live_cases = [c for c in cat.cases if parse_status(ctx, c.status).kind != "obsolete"]
        matrix = Counter((c.type, c.priority) for c in live_cases)
        print(f"## {cat.prefix} · {cat.path}: {n} live cases · with test {cov['test']} ({pct}%) · partial "
              f"{cov['partial']} · to formalize {cov['manual']} · no test {cov['none'] + cov['empty']}")
        prios = ctx.v["priorities"]
        print("\n" + md_row(["Tipo"] + prios + ["Total"]))
        print(md_row(["---"] * (len(prios) + 2)))
        for t in ctx.v["types"]:
            print(md_row([t] + [matrix[(t, p)] for p in prios] + [sum(matrix[(t, p)] for p in prios)]))
        print(md_row(["Total"] + [sum(matrix[(t, p)] for t in ctx.v["types"]) for p in prios] + [n]))
        areas_c = Counter(c.area for c in live_cases)
        print("By area: " + ", ".join(f"{a} {k}" for a, k in areas_c.most_common()))
        for label, items in (("Tests to create — prior manual · to formalize", todo_manual),
                             ("Tests to create — no evidence", todo_none)):
            if not items:
                continue
            print(f"\n{label} ({len(items)}):")
            print(md_row(["ID", "Prioridad", "Nivel", "Caso"]))
            print(md_row(["---"] * 4))
            for c in items[: args.limit]:
                print(md_row([c.id, c.priority, c.level, c.title]))
            if len(items) > args.limit:
                print(f"… {len(items) - args.limit} more (raise --limit)")
        print()
    return 0


def cmd_next_id(ctx: Ctx, args) -> int:
    m = re.fullmatch(r"([A-Z][A-Z0-9]{1,4})-([A-Z0-9]{2,5})", args.prefix_area)
    if not m:
        die("expected PREFIX-AREA, e.g. REP-PER")
    pfx, area = m.groups()
    cats = find_catalogs(ctx)
    owners = [c for c in cats if pfx in c.prefixes]
    if len(owners) > 1:
        print(f"error: prefix {pfx} is used by {', '.join(c.path for c in owners)} — fix that first", file=sys.stderr)
        return 1
    nums = [int(c.id.split("-")[2]) for cat in owners for c in cat.cases if c.prefix == pfx and c.area == area]
    nxt = f"{pfx}-{area}-{(max(nums) + 1 if nums else 1):03d}"
    owner = owners[0].path if owners else "(new prefix: no catalog uses it yet)"
    print(nxt)
    print(f"owner: {owner}", file=sys.stderr)
    return 0


# ──────────────────────────────────────────────────────────────────────────────────────────────
# commands / detect
# ──────────────────────────────────────────────────────────────────────────────────────────────


def cmd_commands(ctx: Ctx, args) -> int:
    cmds = ctx.cfg.get("commands") or {}
    if args.role:
        c = cmds.get(args.role)
        if c is None:
            print(f"commands.{args.role} is not declared in .ways/testing.yaml — ask the person how to run it "
                  f"and record it (ok | pendiente | no aplica)", file=sys.stderr)
            return 3
        status = COMMAND_STATUSES.get(str(c.get("status", "")).strip().lower(), "invalid")
        if status == "pending":
            print(f"PENDING: commands.{args.role} does not exist yet — skip it and say so in the summary; "
                  f"never report it as green", file=sys.stderr)
            return 3
        if status == "n/a":
            print(f"N/A: commands.{args.role} — {c.get('reason') or 'no reason recorded'}", file=sys.stderr)
            return 4
        if status != "ok":
            die(f"commands.{args.role}.status is invalid: {c.get('status')}")
        run = str(c.get("run"))
        if "{ids}" in run:
            if not args.ids:
                die(f"commands.{args.role} needs --ids")
            run = run.replace("{ids}", args.ids)
        if c.get("before"):
            print(f"# before: {c['before']}")
        print(run)
        return 0
    print(md_row(["Rol", "Estado", "Comando", "Notas"]))
    print(md_row(["---"] * 4))
    for role in ROLES + [r for r in cmds if r not in ROLES]:
        c = cmds.get(role)
        if c is None:
            print(md_row([role, "NOT DECLARED", "—", "ask the person"]))
            continue
        notes = []
        if c.get("before"):
            notes.append(f"before: {c['before']}")
        if c.get("includes"):
            notes.append("includes: " + ", ".join(c["includes"]))
        if c.get("reason"):
            notes.append(str(c["reason"]))
        print(md_row([role, c.get("status", "—"), f"`{c.get('run')}`" if c.get("run") else "—", "; ".join(notes) or "—"]))
    checks = ctx.cfg.get("checks") or []
    if checks:
        print("\nChecks (DoD items that are not local commands):")
        for ch in checks:
            print(f"- {ch.get('name')}: {ch.get('how')}")
    return 0


def cmd_detect(ctx: Ctx, args) -> int:
    """Propose a value per command role from the repo's own scripts. Never invents a command."""
    root = ctx.root
    found: dict[str, tuple[str, str]] = {}
    pm = "npm run"
    if os.path.exists(os.path.join(root, "pnpm-lock.yaml")):
        pm = "pnpm"
    elif os.path.exists(os.path.join(root, "yarn.lock")):
        pm = "yarn"
    elif os.path.exists(os.path.join(root, "bun.lockb")) or os.path.exists(os.path.join(root, "bun.lock")):
        pm = "bun run"
    pkg = os.path.join(root, "package.json")
    scripts = {}
    if os.path.exists(pkg):
        try:
            with open(pkg, encoding="utf-8") as fh:
                scripts = json.load(fh).get("scripts", {}) or {}
        except (OSError, json.JSONDecodeError):
            scripts = {}
    want = {
        "verify": ["verify", "check", "ci", "validate"],
        "typecheck": ["typecheck", "type-check", "tsc", "types"],
        "lint": ["lint"],
        "unit": ["test", "test:unit", "unit"],
        "e2e": ["test:e2e", "e2e", "playwright", "cypress", "test:integration"],
        "mutation": ["test:mutation", "mutation", "stryker"],
        "coverage": ["test:coverage", "coverage"],
    }
    for role, names in want.items():
        for n in names:
            if n in scripts:
                found[role] = (f"{pm} {n}" if pm != "npm run" or n not in ("test",) else "npm test", f"package.json scripts.{n}: {scripts[n]}")
                break
    e2e_cmd = scripts.get(next((n for n in want["e2e"] if n in scripts), ""), "")
    if "playwright" in e2e_cmd or os.path.exists(os.path.join(root, "playwright.config.ts")):
        found["e2e_single"] = (f'{pm} exec playwright test -g "{{ids}}"' if pm != "npm run" else 'npx playwright test -g "{ids}"',
                               "Playwright detected")
    elif "cypress" in e2e_cmd:
        found["e2e_single"] = ('npx cypress run --env grep="{ids}"', "Cypress detected (needs @cypress/grep)")
    if os.path.exists(os.path.join(root, "tsconfig.json")):
        found.setdefault("script", (f"{pm} exec tsx -e" if pm != "npm run" else "npx tsx -e", "TypeScript project"))
    mk = os.path.join(root, "Makefile")
    if os.path.exists(mk):
        with open(mk, encoding="utf-8", errors="replace") as fh:
            targets = set(re.findall(r"^([A-Za-z][\w-]*):", fh.read(), re.M))
        for role, names in want.items():
            if role not in found:
                for n in names:
                    if n.replace(":", "-") in targets:
                        found[role] = (f"make {n.replace(':', '-')}", f"Makefile target {n}")
                        break
    if os.path.exists(os.path.join(root, "pyproject.toml")) or os.path.exists(os.path.join(root, "pytest.ini")):
        found.setdefault("unit", ("pytest", "Python project (pytest)"))
        found.setdefault("script", ("python -c", "Python project"))
    if os.path.exists(os.path.join(root, "go.mod")):
        found.setdefault("unit", ("go test ./...", "Go module"))
        found.setdefault("lint", ("go vet ./...", "Go module"))
    dod = None
    for cand in ("CLAUDE.md", "CONTRIBUTING.md", "AGENTS.md", "README.md"):
        p = os.path.join(root, cand)
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="replace") as fh:
                m = re.search(r"^#+\s*(Definition of Done|Definici[oó]n de (?:hecho|terminado)|DoD)\b.*$", fh.read(), re.M | re.I)
            if m:
                slug = re.sub(r"[^\w\s-]", "", m.group(1).lower()).strip().replace(" ", "-")
                dod = f"{cand}#{slug}"
                break
    print(f"dod: {dod or 'NOT FOUND — propose a minimal DoD (types, lint, tests, security scans) and ask'}")
    print("commands:")
    for role in ROLES:
        if role in found:
            run, why = found[role]
            print(f"  {role + ':':<12} {{ run: '{run}', status: ok }}   # detected — {why}")
        else:
            print(f"  {role + ':':<12} {{ status: pendiente }}   # not found — ask: create it, give another command, or 'no aplica' + reason")
    if "verify" not in found and any(r in found for r in ("typecheck", "lint", "unit")):
        parts = [found[r][0] for r in ("typecheck", "lint", "unit") if r in found]
        print(f"# suggestion: no 'verify' script — propose one that chains: {' && '.join(parts)} (create only if approved)")
    return 0


# ──────────────────────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────────────────────


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="testing_tools.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".", help="repo root (default: current directory)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check", help="validate one catalog or (--all) every catalog + index + tests + config")
    p.add_argument("catalog", nargs="?")
    p.add_argument("--all", action="store_true")
    p.add_argument("--strict", action="store_true", help="treat warnings as errors")
    p.add_argument("--verbose", action="store_true")

    p = sub.add_parser("index", help="regenerate the global index from the catalogs")
    p.add_argument("--stdout", action="store_true")

    p = sub.add_parser("impact", help="list existing cases touched by routes / FRs / files / text")
    p.add_argument("--routes", nargs="+", help="one or more routes (space or comma separated)")
    p.add_argument("--frs", help="PREFIX:1,2-4;PREFIX2:5")
    p.add_argument("--files", nargs="+", help="one or more files (space or comma separated)")
    p.add_argument("--grep", help="case-insensitive regex over title, Gherkin and coverage (e.g. '\\b8 h\\b')")
    p.add_argument("--areas", nargs="+")
    p.add_argument("--limit", type=int, default=40)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("evidence", help="find candidate prior evidence for a case / routes / terms")
    p.add_argument("--case")
    p.add_argument("--routes", nargs="+")
    p.add_argument("--terms", nargs="+", help="UI texts or identifiers (space or comma separated)")
    p.add_argument("--no-gh", action="store_true")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("coverage", help="coverage counts and tests to create")
    p.add_argument("catalog", nargs="?")
    p.add_argument("--all", action="store_true")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("next-id", help="next free ID for PREFIX-AREA")
    p.add_argument("prefix_area")

    p = sub.add_parser("commands", help="show the command roles, or resolve one (--role)")
    p.add_argument("--role")
    p.add_argument("--ids")

    sub.add_parser("detect", help="propose command values from the repo's scripts (for incu-way-init)")

    args = ap.parse_args(argv)
    ctx = load_ctx(args.root, require=args.cmd not in ("detect",))
    handler = {"check": cmd_check, "index": cmd_index, "impact": cmd_impact, "evidence": cmd_evidence,
               "coverage": cmd_coverage, "next-id": cmd_next_id, "commands": cmd_commands, "detect": cmd_detect}
    return handler[args.cmd](ctx, args)


if __name__ == "__main__":
    sys.exit(main())
