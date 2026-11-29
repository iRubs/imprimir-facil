#!/usr/bin/env python3
"""Genera fuente y archivos de Arch con checksum real, sin autorreferencia."""

from __future__ import annotations

import argparse
import hashlib
import shutil
import tarfile
from pathlib import Path

from stage import ROOT


def release(output: Path) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    source = output / "imprimirfacil-0.1.0.tar.gz"
    with tarfile.open(source, "w:gz") as archive:
        for path in sorted(ROOT.rglob("*")):
            relative = path.relative_to(ROOT)
            if any(
                part
                in {
                    "dist",
                    ".git",
                    ".pytest_cache",
                    ".ruff_cache",
                    "__pycache__",
                    "build",
                }
                or part.endswith(".egg-info")
                for part in relative.parts
            ):
                continue
            if (
                relative.as_posix()
                in {"packaging/arch/PKGBUILD", "packaging/arch/.SRCINFO"}
                or path.suffix == ".pyc"
            ):
                continue
            if path.is_file():
                archive.add(path, arcname=str(Path("imprimirfacil-0.1.0") / relative))
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    pkg = (
        (ROOT / "packaging/arch/PKGBUILD.in")
        .read_text()
        .replace("SOURCE_SHA256", digest)
    )
    (output / "PKGBUILD").write_text(pkg)
    # .SRCINFO con la misma metadata que el PKGBUILD; comprobado por test.
    info = [
        "pkgbase = imprimirfacil",
        "\tpkgdesc = Impresión sencilla con GTK3, PDF y colas CUPS para Epson L3250",
        "\tpkgver = 0.1.0",
        "\tpkgrel = 1",
        "\tarch = any",
        "\tlicense = MIT",
        "\tmakedepends = python",
    ]
    import re

    for field in ("depends", "optdepends"):
        line = next(line for line in pkg.splitlines() if line.startswith(field + "="))
        for value in re.findall(r"'([^']*)'", line):
            info.append(f"\t{field} = {value}")
    info += [
        "\tsource = imprimirfacil-0.1.0.tar.gz",
        f"\tsha256sums = {digest}",
        "",
        "pkgname = imprimirfacil",
        "",
    ]
    (output / ".SRCINFO").write_text("\n".join(info))
    for name in ("PKGBUILD", ".SRCINFO"):
        dest = ROOT / "packaging/arch" / name
        if (output / name).resolve() != dest.resolve():
            shutil.copyfile(output / name, dest)
    return source


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist/arch")
    print(release(parser.parse_args().output))
