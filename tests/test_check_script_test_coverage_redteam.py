"""Check the limits of the static script-reference inventory."""

from pathlib import Path

import pytest

from scripts.check_script_test_coverage import run


@pytest.mark.parametrize(
    "source",
    [
        "# We should test check_foo.py eventually",
        '"""check_foo.py"""',
        "file = 'check_foo.yaml'",
        "name = 'check_foo-bar'",
        "check_foo = 1",
        "name = 'check_foobar'",
        "name = 'recheck_foo'",
        "from src import check_foo",
        "path = 'examples/check_foo.py'",
        "path = Path('examples') / 'check_foo.py'",
        "path = f'check_foo.py{suffix}'",
    ],
)
def test_unrelated_text_does_not_reference_a_check(tmp_path: Path, source: str):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "check_foo.py").touch()
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_check_foo.py").write_text(source, encoding="utf-8")

    result, passed = run(tmp_path)

    assert not passed
    assert result["uncovered_scripts"] == ["check_foo.py"]
    assert result["dead_test_files"] == ["test_check_foo.py"]


@pytest.mark.parametrize(
    "path", ["Path('.') / 'scripts/check_foo.py'", "f'{root}/scripts/check_foo.py'"]
)
def test_fixed_script_path_in_test_code_counts(tmp_path: Path, path: str):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "check_foo.py").touch()
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_check_foo.py").write_text(f"target = {path}", encoding="utf-8")
    result, passed = run(tmp_path)
    assert passed, result


def test_unreadable_python_prevents_a_complete_inventory(tmp_path: Path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "check_foo.py").touch()
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_valid.py").write_text("import scripts.check_foo", encoding="utf-8")
    (tests / "test_broken.py").write_text("def (", encoding="utf-8")

    result, passed = run(tmp_path)

    assert not passed
    assert result["invalid_test_files"] == ["test_broken.py"]
