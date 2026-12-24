import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT_NAME = "element.py"
ARGS = ["14", "Si", "Silicon"]


@pytest.fixture(scope="module")
def script() -> str:
    """Path to the installed CLI script, preferring the active environment."""
    search_path = str(Path(sys.executable).parent)
    # on Windows the console script is installed as ``element.py.exe`` and
    # ``which`` does not append the extension when the name ends in ``.py``
    path = shutil.which(SCRIPT_NAME, path=search_path) or shutil.which(
        f"{SCRIPT_NAME}.exe", path=search_path
    )
    assert path is not None, (
        f"{SCRIPT_NAME} is not installed in {search_path}: "
        f"{sorted(p.name for p in Path(search_path).iterdir())}"
    )
    return path


def run(script: str, arg: str) -> subprocess.CompletedProcess:
    return subprocess.run([script, arg], capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize("arg", ARGS)
def test_cli_runs(script, arg):
    result = run(script, arg)
    assert result.returncode == 0, result.stderr
    assert "Properties" in result.stdout
    assert "Atomic number" in result.stdout


def test_cli_args_resolve_to_same_element(script):
    outputs = {arg: run(script, arg).stdout for arg in ARGS}
    assert len(set(outputs.values())) == 1
