import os
import subprocess
import sys

import pytest


@pytest.fixture
def run_cli(tmp_path):
    for package, entries in [
        ("bank", "mybank = my_map\ndefault = unused\nshared = my_map"),
        ("other", "shared = unused\nother_bank = unused"),
        ("broken", "unavailable = absent_plugin\nempty = no_mapping"),
    ]:
        info = tmp_path / f"{package}-1.0.dist-info"
        info.mkdir()
        (info / "METADATA").write_text(f"Name: {package}\nVersion: 1.0\n")
        (info / "entry_points.txt").write_text(f"[csv2ofx.mappings]\n{entries}\n")
    (tmp_path / "no_mapping.py").write_text("not_a_mapping = {}\n")
    (tmp_path / "unused.py").write_text("raise AssertionError('unexpected import')\n")
    (tmp_path / "my_map.py").write_text(
        "from csv2ofx.mappings.default import mapping as base\n"
        "mapping = dict(base, payee='Installed payee')\n"
    )

    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "csv2ofx", *args],
            env=dict(os.environ, PYTHONPATH=str(tmp_path), PYTHONUTF8="1"),
            capture_output=True,
            check=False,
            encoding="utf-8",
        )

    return run


def test_list_mappings_without_loading(run_cli):
    result = run_cli("--list-mappings")
    assert result.returncode == 0, result.stderr
    names = result.stdout.strip().split(", ")
    assert {"mybank", "other_bank"} <= set(names)
    assert names.count("default") == names.count("shared") == 1


@pytest.mark.parametrize("name", ["mybank", "default"])
def test_load_only_selected_mapping(run_cli, name):
    result = run_cli("-m", name, "data/test/default.csv")
    assert result.returncode == 0, result.stderr
    assert "<STMTTRN>" in result.stdout
    assert ("Installed payee" in result.stdout) == (name == "mybank")


def test_ambiguous_mapping(run_cli):
    result = run_cli("-m", "shared", "data/test/default.csv")
    assert result.returncode == 2
    assert "multiple installed mappings named 'shared'" in result.stderr


@pytest.mark.parametrize("name", ["unavailable", "empty"])
def test_invalid_installed_mapping_reports_name(run_cli, name):
    result = run_cli("-m", name, "data/test/default.csv")
    assert result.returncode == 2
    assert f"installed mapping {name!r}" in result.stderr
    assert "Traceback" not in result.stderr
    assert not result.stdout
