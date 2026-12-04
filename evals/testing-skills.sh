#!/usr/bin/env bash
# Guards the testing integration: the two testing skills + the incu-way-tester agent, their
# project-agnostic config (.ways/testing.yaml), the script that does the mechanical work, and the
# hooks into incu-way-development / incu-way-bugs / incu-way-init / incu-way-prepare-pr.
# Also runs the testing_tools.py unit tests (stdlib only).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CAT="skills/incu-way-test-catalog"
CYC="skills/incu-way-test-cycle"

fail() {
  printf 'FAIL: %s\n' "$1" >&2
  exit 1
}

require_file() {
  [ -f "$ROOT_DIR/$1" ] || fail "missing file: $1"
}

require_contains() {
  grep -Fq -- "$2" "$ROOT_DIR/$1" || fail "$1 is missing required text: $2"
}

# 1. Shape of the two skills and the agent.
for f in "$CAT/SKILL.md" "$CAT/agents/openai.yaml" "$CAT/agent/incu-way-tester.md" \
         "$CAT/references/catalog-format.md" "$CAT/templates/testing.template.yaml" \
         "$CAT/templates/e2e-playbook.template.md" "$CAT/scripts/testing_tools.py" \
         "$CAT/scripts/tests/test_testing_tools.py" \
         "$CYC/SKILL.md" "$CYC/agents/openai.yaml" "$CYC/references/e2e-principles.md"; do
  require_file "$f"
done
require_contains "$CAT/SKILL.md" "name: incu-way-test-catalog"
require_contains "$CYC/SKILL.md" "name: incu-way-test-cycle"
require_contains "$CAT/agent/incu-way-tester.md" "name: incu-way-tester"
require_contains "$CAT/SKILL.md" 'subagent_type: "incu-way-tester"'
require_contains "$CAT/SKILL.md" "agent/incu-way-tester.md"           # generic-agent fallback path

# 2. No project leaks inside the skills: everything specific comes from .ways/testing.yaml.
if grep -RInE -i 'pulse|ipul|/metricas|supabase|recharts|lib/core|:3100|pnpm (verify|test:e2e|e2e:db)' \
     "$ROOT_DIR/$CAT" "$ROOT_DIR/$CYC" --include='*.md' --include='*.yaml'; then
  fail "a testing skill hard-codes a project's paths/commands — move them to .ways/testing.yaml"
fi
require_contains "$CAT/SKILL.md" ".ways/testing.yaml"
require_contains "$CYC/SKILL.md" ".ways/testing.yaml"
require_contains "$CAT/SKILL.md" "propose running \`incu-way-init\`"

# 3. Command roles: every role in the template, with the three statuses; pending is never green.
for role in verify typecheck lint unit e2e e2e_single mutation coverage script; do
  grep -Eq "^  $role: " "$ROOT_DIR/$CAT/templates/testing.template.yaml" || fail "template is missing command role: $role"
done
require_contains "$CAT/templates/testing.template.yaml" "pendiente"
require_contains "$CAT/templates/testing.template.yaml" "no aplica"
require_contains "$CYC/SKILL.md" "never report it as green"
require_contains "$CYC/SKILL.md" "The Definition of Done decides what has to pass"

# 4. Catalog format: status, the four coverage values, regression origin.
for t in "Vigente" "Modificado por" "Obsoleto por" "Manual previa:" "a formalizar" "Sin test · sin evidencia" "Origen: bug" "never deleted"; do
  require_contains "$CAT/references/catalog-format.md" "$t"
done

# 5. Hooks into the existing flows.
require_contains "skills/incu-way-development/SKILL.md" "## Impact on existing test cases"
require_contains "skills/incu-way-development/SKILL.md" "testing_tools.py impact"
require_contains "skills/incu-way-development/SKILL.md" "incu-way-test-cycle"
require_contains "skills/incu-way-development/SKILL.md" "check --all"
require_contains "skills/incu-way-development/SKILL.md" "## Shared surfaces in the diff"
require_contains "skills/incu-way-development/SKILL.md" "no path filter and no name filter"
require_contains "skills/incu-way-development/SKILL.md" "Read the **whole diff**"
require_contains "skills/incu-way-bugs/SKILL.md" "## Shared surfaces in the diff"
require_contains "skills/incu-way-bugs/SKILL.md" "A filtered run is not green"
require_contains "skills/incu-way-test-cycle/SKILL.md" "unfiltered commands"
require_contains "skills/incu-way-init/SKILL.md" "shared.globs"
require_contains "skills/incu-way-init/claude.template.md" "## Shared changes (MANDATORY)"
require_contains "$CAT/templates/testing.template.yaml" "shared:"
require_contains "ways/rulepacks/incu-base/rules/shared-change.md" "never \"green\""
require_contains "way.yaml" "rules/shared-change.md"
require_contains "skills/incu-way-bugs/SKILL.md" "## Existing test cases"
require_contains "skills/incu-way-bugs/SKILL.md" "## Impact on existing test cases"
require_contains "skills/incu-way-bugs/SKILL.md" "Origen: bug {slug}"
require_contains "skills/incu-way-bugs/SKILL.md" "**ask the person**"
require_contains "skills/incu-way-init/SKILL.md" "### 2.5 — Testing configuration"
require_contains "skills/incu-way-init/SKILL.md" "testing_tools.py --root . detect"
require_contains "skills/incu-way-init/SKILL.md" "never overwrite an existing \`.ways/testing.yaml\`"
require_contains "skills/incu-way-prepare-pr/SKILL.md" "docs/testing/INDEX.md"

# 6. Installed from the family manifest.
require_contains "way.yaml" "path: skills/incu-way-test-catalog"
require_contains "way.yaml" "path: skills/incu-way-test-cycle"

# 7. Unit tests of the script.
python3 -m unittest discover -s "$ROOT_DIR/$CAT/scripts/tests" >/dev/null 2>&1 \
  || { python3 -m unittest discover -s "$ROOT_DIR/$CAT/scripts/tests" 2>&1 | tail -20; fail "testing_tools.py unit tests failed"; }

# 8. The behavior-eval fixture for the plan's impact section stays valid.
FIX="$ROOT_DIR/evals/v0.2.0/tasks/dev-plan-impact-on-test-cases/fixture"
python3 "$ROOT_DIR/$CAT/scripts/testing_tools.py" --root "$FIX" check --all >/dev/null \
  || fail "dev-plan-impact-on-test-cases fixture no longer passes testing_tools.py check --all"

printf 'PASS: testing skills are project-agnostic, wired into dev/bugs/init/prepare-pr, and testing_tools.py tests pass\n'
