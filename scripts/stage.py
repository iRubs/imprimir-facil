#!/usr/bin/env python3
"""Construye un árbol /usr sin instalar nada. Solo necesita biblioteca estándar."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def stage(destination: Path) -> None:
    lib = destination / "usr/lib/imprimirfacil"
    lib.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        ROOT / "src/imprimirfacil",
        lib / "imprimirfacil",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        dirs_exist_ok=True,
    )
    scripts = {
        "usr/bin/imprimirfacil": "from imprimirfacil.cli.main import main\nraise SystemExit(main())\n",
        "usr/bin/imprimirfacil-thunar": "from imprimirfacil.core.desktop import thunar_main\nraise SystemExit(thunar_main())\n",
        "usr/lib/imprimirfacil/admin-helper": "from imprimirfacil.core.admin import main\nraise SystemExit(main())\n",
    }
    for name, code in scripts.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            '#!/usr/bin/python3 -I\nimport sys\nsys.path.insert(0, "/usr/lib/imprimirfacil")\n'
            + code,
            encoding="utf-8",
        )
        path.chmod(0o755)
    for source, target in [
        ("data/imprimirfacil.desktop", "usr/share/applications/imprimirfacil.desktop"),
        (
            "data/icons/imprimirfacil.svg",
            "usr/share/icons/hicolor/scalable/apps/imprimirfacil.svg",
        ),
        (
            "data/polkit/org.imprimirfacil.policy",
            "usr/share/polkit-1/actions/org.imprimirfacil.policy",
        ),
        ("LICENSE", "usr/share/licenses/imprimirfacil/LICENSE"),
        ("README.md", "usr/share/doc/imprimirfacil/README.md"),
        ("CHANGELOG.md", "usr/share/doc/imprimirfacil/CHANGELOG.md"),
    ]:
        dest = destination / target
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, dest)
    shutil.copytree(
        ROOT / "docs",
        destination / "usr/share/doc/imprimirfacil/docs",
        dirs_exist_ok=True,
    )
    for mo in (ROOT / "data/locale").glob("*/LC_MESSAGES/*.mo"):
        target = destination / "usr/share/locale" / mo.relative_to(ROOT / "data/locale")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(mo, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    stage(parser.parse_args().destination)
