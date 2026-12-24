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
    # on Windows the launcher is ``element.exe`` (uv strips the ``.py`` suffix),
    # ``element.py.exe`` (pip) or ``element.cmd`` (poetry) and ``which`` only
    # resolves names carrying an extension from ``PATHEXT``
    for name in (SCRIPT_NAME, f"{SCRIPT_NAME}.exe", "element.exe", "element.cmd"):
        path = shutil.which(name, path=search_path)
        if path is not None:
            return path
    raise AssertionError(f"{SCRIPT_NAME} is not installed in {search_path}")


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
