import subprocess

import pytest

from imprimirfacil.core import system
from imprimirfacil.core.errors import UserError


def test_no_shell_and_timeout(monkeypatch):
    monkeypatch.setattr(system.shutil, "which", lambda _: "/usr/bin/tool")
    calls = []

    def execute(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, "ok", "")

    monkeypatch.setattr(system.subprocess, "run", execute)
    assert system.run(["tool", "ñ;$(whoami)"]) == "ok"
    assert calls[0][0][1] == "ñ;$(whoami)"
    assert not calls[0][1].get("shell", False)

    def timeout(args, **kwargs):
        raise subprocess.TimeoutExpired(args, 5)

    monkeypatch.setattr(system.subprocess, "run", timeout)
    with pytest.raises(UserError, match="demasiado"):
        system.run(["tool"])


@pytest.mark.parametrize(
    "content,expected",
    [
        ('ID=linuxmint\nID_LIKE="ubuntu debian"', "debian"),
        ("ID=arch", "arch"),
        ("ID=ubuntu\nID_LIKE=debian", "debian"),
    ],
)
def test_distribution_detection(tmp_path, content, expected):
    path = tmp_path / "os-release"
    path.write_text(content)
    assert system.distro(path) == expected
