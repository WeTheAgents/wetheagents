#!/usr/bin/env python3
"""Inventory check scripts referenced by top-level test files.

A reference is a Python import or a script filename used in code. The legacy
JSON fields uncovered_scripts and dead_test_files list missing references.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any


def discover_check_scripts(root: Path) -> list[Path]:
    """Return all scripts/check_*.py files, sorted by name."""
    scripts_dir = root / "scripts"
    if not scripts_dir.is_dir():
        return []
    return sorted(scripts_dir.glob("check_*.py"))


def discover_test_files(root: Path) -> list[Path]:
    """Return all tests/test_*.py files, sorted by name."""
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return []
    return sorted(tests_dir.glob("test_*.py"))


def discover_check_test_files(root: Path) -> list[Path]:
    """Return all tests/test_check_*.py files, sorted by name."""
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return []
    return sorted(tests_dir.glob("test_check_*.py"))


def script_references(path: Path, script_names: set[str]) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    references = set()
    # Standalone strings include docstrings and never invoke or locate a script.
    ignored = {node.value for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            ignored.update(node.values)
            if node.values and isinstance(node.values[-1], ast.Constant):
                suffix = node.values[-1]
                if suffix.value.replace("\\", "/").startswith("/"):
                    ignored.discard(suffix)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            directory = node.left
            if isinstance(directory, ast.Call) and directory.args:
                directory = directory.args[-1]
            elif isinstance(directory, ast.BinOp) and isinstance(directory.op, ast.Div):
                directory = directory.right
            if isinstance(directory, ast.Constant) and isinstance(directory.value, str):
                parent = (
                    directory.value.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
                )
                filename = node.right
                if (
                    parent != "scripts"
                    and isinstance(filename, ast.Constant)
                    and isinstance(filename.value, str)
                    and "/" not in filename.value.replace("\\", "/")
                ):
                    ignored.add(node.right)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                references.add(alias.name.removeprefix("scripts.") + ".py")
        elif isinstance(node, ast.ImportFrom) and not node.level:
            if node.module == "scripts":
                references.update(alias.name + ".py" for alias in node.names)
            elif node.module:
                references.add(node.module.removeprefix("scripts.") + ".py")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node not in ignored
        ):
            name = node.value.replace("\\", "/")
            if "/" not in name:
                references.add(name)
            elif name.rsplit("/", 2)[-2] == "scripts":
                references.add(name.rsplit("/", 1)[1])
    return references & script_names


def _summary(
    *,
    script_count: int,
    test_count: int,
    uncovered_scripts: list[str],
    dead_test_files: list[str],
) -> str:
    """Build a short human-readable summary."""
    if script_count == 0:
        return "no scripts/check_*.py files found"

    if not uncovered_scripts and not dead_test_files:
        return (
            f"all {script_count} check scripts have references in test code "
            f"({test_count} test files scanned)"
        )

    parts = [
        f"{script_count} check scripts scanned",
        f"{test_count} test files scanned",
    ]

    if uncovered_scripts:
        count = len(uncovered_scripts)
        noun = "script" if count == 1 else "scripts"
        names = ", ".join(uncovered_scripts)
        parts.append(f"{count} unreferenced {noun}: {names}")

    if dead_test_files:
        count = len(dead_test_files)
        noun = "file" if count == 1 else "files"
        names = ", ".join(dead_test_files)
        parts.append(f"{count} check-test {noun} with no script references: {names}")

    return "; ".join(parts)


def run(root: Path) -> tuple[dict[str, Any], bool]:
    """Check that every check script is referenced by at least one test file."""
    check_scripts = discover_check_scripts(root)
    test_files = discover_test_files(root)
    check_test_files = discover_check_test_files(root)

    if not check_scripts:
        result = {
            "status": "PASS",
            "uncovered_scripts": [],
            "dead_test_files": [],
            "summary": _summary(
                script_count=0,
                test_count=len(test_files),
                uncovered_scripts=[],
                dead_test_files=[],
            ),
        }
        return result, True

    script_names = {path.name for path in check_scripts}
    by_test = {}
    invalid_test_files = []
    for path in test_files:
        try:
            by_test[path] = script_references(path, script_names)
        except (OSError, UnicodeError, SyntaxError):
            invalid_test_files.append(path.name)
    uncovered_scripts = sorted(script_names.difference(*by_test.values()))
    dead_test_files = sorted(
        path.name for path in check_test_files if path in by_test and not by_test[path]
    )

    passed = not (uncovered_scripts or dead_test_files or invalid_test_files)
    result = {
        "status": "PASS" if passed else "FAIL",
        "uncovered_scripts": uncovered_scripts,
        "dead_test_files": dead_test_files,
        "summary": _summary(
            script_count=len(check_scripts),
            test_count=len(test_files),
            uncovered_scripts=uncovered_scripts,
            dead_test_files=dead_test_files,
        ),
    }
    if invalid_test_files:
        result["invalid_test_files"] = invalid_test_files
        result["summary"] = "Could not inspect test files: " + ", ".join(
            invalid_test_files
        )
    return result, passed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=None,
        help="Repository root (default: auto-detected from script location)",
    )
    args = parser.parse_args(argv)

    if args.root:
        root = Path(args.root).resolve()
    else:
        root = Path(__file__).resolve().parent.parent

    result, passed = run(root)
    print(json.dumps(result, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
