import os
import shutil
import subprocess
import sys
from pathlib import Path

from imprimirfacil.core.documents import reader


def test_real_cli_with_unicode_and_shell_metacharacters(pdf, tmp_path):
    source = tmp_path / "María $(echo no-ejecutar) ñ.pdf"
    shutil.copyfile(pdf, source)
    folder = tmp_path / "Cola ñ"
    env = {
        **os.environ,
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")
        + os.pathsep
        + os.getenv("PYTHONPATH", ""),
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_STATE_HOME": str(tmp_path / "state"),
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "imprimirfacil.cli.main",
            "--bn",
            "--simular",
            str(folder),
            "--copias",
            "2",
            "--paginas",
            "2-3",
            str(source),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "SIMULACIÓN" in result.stdout
    assert len(reader(folder / "job-1.pdf").pages) == 2
    assert not (tmp_path / "no-ejecutar").exists()
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "imprimirfacil.cli.main",
            "--bn",
            "--simular",
            str(folder),
            "--paginas",
            "0",
            str(source),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode == 1
    assert "páginas entre" in result.stderr
    assert not (folder / "job-2.pdf").exists()
