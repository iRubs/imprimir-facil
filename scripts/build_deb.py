#!/usr/bin/env python3
"""Genera formato Debian 2.0 (ar + tar.gz) sin necesitar dpkg en Arch."""

from __future__ import annotations

import argparse
import io
import os
import tarfile
import tempfile
from pathlib import Path

from stage import ROOT, stage


def tar_bytes(folder: Path) -> bytes:
    stream = io.BytesIO()
    epoch = int(os.getenv("SOURCE_DATE_EPOCH", "1795046400"))
    with tarfile.open(
        fileobj=stream, mode="w:gz", format=tarfile.GNU_FORMAT
    ) as archive:
        for path in sorted(folder.rglob("*")):
            info = archive.gettarinfo(
                str(path), arcname="./" + str(path.relative_to(folder))
            )
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            info.mtime = epoch
            info.mode = 0o755 if path.is_dir() or os.access(path, os.X_OK) else 0o644
            if path.is_file():
                with path.open("rb") as source:
                    archive.addfile(info, source)
            else:
                archive.addfile(info)
    return stream.getvalue()


def build(output: Path) -> Path:
    with tempfile.TemporaryDirectory(prefix="imprimirfacil-deb-") as temp:
        work = Path(temp)
        data, control = work / "data", work / "control"
        control.mkdir()
        stage(data)
        (control / "control").write_text(
            (ROOT / "packaging/debian/control").read_text(), encoding="utf-8"
        )
        (control / "postinst").write_text(
            "#!/bin/sh\nset -e\nif command -v update-desktop-database >/dev/null; then update-desktop-database -q || true; fi\nif command -v gtk-update-icon-cache >/dev/null; then gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true; fi\n",
            encoding="utf-8",
        )
        (control / "postinst").chmod(0o755)
        (control / "postrm").write_text(
            (control / "postinst").read_text(), encoding="utf-8"
        )
        (control / "postrm").chmod(0o755)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("wb") as deb:
            deb.write(b"!<arch>\n")
            for name, body in [
                ("debian-binary", b"2.0\n"),
                ("control.tar.gz", tar_bytes(control)),
                ("data.tar.gz", tar_bytes(data)),
            ]:
                header = f"{name + '/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(body):<10}`\n"
                deb.write(header.encode("ascii"))
                deb.write(body)
                if len(body) % 2:
                    deb.write(b"\n")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=ROOT / "dist/imprimirfacil_0.1.0-1_all.deb"
    )
    print(build(parser.parse_args().output))
