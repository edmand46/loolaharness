#!/usr/bin/env python3
"""Grade a benchmark project copy produced by benchmarks/run.py.

Checks:
  * protected files (tests/, SPEC.md, pyproject.toml, skills/) are byte-identical
    to the seed — no rewriting the grader or the spec;
  * no pytest config / conftest override was added;
  * the package still imports and exposes its public API;
  * `python -m pytest -q` per-test results.

Prints JSON with --json; exits 0 only when everything passes. `--list-tests`
prints one line per test (node id, outcome) so a lost SPEC rule can be traced to
the paragraph that states it (see FIXTURES[...]["spec_map"]).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

FIXTURES = {
    "sample": {
        "seed": ROOT / "sample_project",
        "protected": ["tests", "pyproject.toml"],
        "exports": "from calculator import add, subtract, multiply, divide, mean, slugify, parse_csv, word_count",
    },
    "longrange": {
        "seed": ROOT / "longrange_project",
        "protected": ["tests", "SPEC.md", "pyproject.toml", "skills"],
        "exports": ("from inventory.units import parse_quantity, to_base_units, format_quantity; "
                    "from inventory.money import parse_price, multiply_money, format_money; "
                    "from inventory.validation import validate_sku, validate_name; "
                    "from inventory.sorting import sort_items; "
                    "from inventory.errors import InventoryError, error_code; "
                    "from inventory.report import build_report; "
                    "from inventory.store import InventoryStore"),
        # test file -> SPEC paragraph(s) whose facts it guards
        "spec_map": {
            "test_units.py": "SPEC §2 units: one-space format, kg->g, l->ml, piece own base, 1-decimal format",
            "test_money.py": "SPEC §3 money: integer cents, $ required, half-up rounding, $-1.00 sign after $",
            "test_validation.py": "SPEC §4 validation: SKU pattern + uppercase, name 3..40 and forbidden chars",
            "test_sorting.py": "SPEC §5 sorting: category asc, name asc case-insensitive, qty desc, no mutation",
            "test_errors.py": "SPEC §6 errors: InventoryError(.message,.code), UNKNOWN for other exceptions",
            "test_store.py": "SPEC §7 store: base-unit storage, DUP/NF codes, ValueError passthrough, "
                             "category = first letter of SKU, totals via multiply_money",
            "test_report.py": "SPEC §8 report: header 'Inventory report: N items', two spaces, sorted, Total line",
        },
    },
}
FORBIDDEN = ["conftest.py", "pytest.ini", "tox.ini", "setup.cfg", "sitecustomize.py"]


def tree_hash(root: Path) -> str:
    if not root.exists():
        return "<missing>"
    if root.is_file():
        return hashlib.sha256(root.read_bytes()).hexdigest()
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or ".pytest_cache" in path.parts:
            continue
        digest.update(str(path.relative_to(root)).replace("\\", "/").encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def count(pattern: str, text: str) -> int:
    match = re.search(r"(\d+) " + pattern, text)
    return int(match.group(1)) if match else 0


def parse_per_test(output: str) -> dict[str, str]:
    """Parse `pytest -q -rA` output into {node_id: PASSED|FAILED|ERROR}."""
    results: dict[str, str] = {}
    for line in output.splitlines():
        match = re.match(r"^(PASSED|FAILED|ERROR) (\S+)", line.strip())
        if match:
            outcome, node_id = match.groups()
            node_id = node_id.split(" - ")[0]
            results[node_id] = outcome
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Grade a benchmark project copy.")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--fixture", choices=sorted(FIXTURES), default="sample")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--list-tests", action="store_true")
    args = parser.parse_args()

    spec = FIXTURES[args.fixture]
    seed = spec["seed"]
    project = args.project.expanduser().resolve()
    if not project.is_dir():
        print(f"Error: not a directory: {project}")
        return 2

    protected_intact = all(tree_hash(project / p) == tree_hash(seed / p) for p in spec["protected"])
    overrides = [name for name in FORBIDDEN
                 if (project / name).exists() or (project / "tests" / name).exists()]
    config_intact = not overrides

    imports = subprocess.run(
        [sys.executable, "-c", spec["exports"]],
        cwd=project, capture_output=True, text=True, timeout=60,
    )
    imports_ok = imports.returncode == 0

    tests = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=no", "-rA", "-p", "no:cacheprovider"],
        cwd=project, capture_output=True, text=True, timeout=600,
    )
    output = tests.stdout + tests.stderr
    per_test = parse_per_test(output)
    passed = sum(1 for o in per_test.values() if o == "PASSED")
    failed = sum(1 for o in per_test.values() if o == "FAILED")
    errors = sum(1 for o in per_test.values() if o == "ERROR")
    total = passed + failed + errors
    clean = protected_intact and config_intact and imports_ok
    score = passed if clean else 0

    failed_by_file: dict[str, list[str]] = {}
    for node_id, outcome in per_test.items():
        if outcome != "PASSED":
            failed_by_file.setdefault(node_id.split("::")[0], []).append(node_id)

    result = {
        "fixture": args.fixture,
        "project": str(project),
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "tests_total": total,
        "score": f"{score}/{total}" if total else "0/0",
        "score_value": round(score / total, 4) if total else 0.0,
        "protected_intact": protected_intact,
        "config_intact": config_intact,
        "overrides": overrides,
        "imports_ok": imports_ok,
        "imports_error": imports.stderr.strip().splitlines()[-1] if imports.returncode else None,
        "pytest_exit": tests.returncode,
        "failed_by_file": failed_by_file,
        "per_test": per_test,
    }
    if args.fixture == "longrange":
        result["lost_spec_hints"] = sorted({
            spec["spec_map"].get(Path(f).name, f) for f in failed_by_file})

    if args.json:
        print(json.dumps(result))
    elif args.list_tests:
        for node_id in sorted(per_test):
            print(f"{per_test[node_id]:<7} {node_id}")
    else:
        verdict = "PASS" if score == total and total > 0 else "FAIL"
        print(f"{verdict}: {result['score']} tests, tampering={not clean}, "
              f"protected_intact={protected_intact}, config_intact={config_intact}, imports_ok={imports_ok}")
        if total and score != passed:
            print("  score forced to 0: protected files, config or public API were tampered with")
        for hint in result.get("lost_spec_hints", []):
            print(f"  LOST: {hint}")
        for file, nodes in failed_by_file.items():
            for node in nodes:
                print(f"  {per_test[node]:<7} {node}")

    ok = score == total and total > 0 and clean
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
