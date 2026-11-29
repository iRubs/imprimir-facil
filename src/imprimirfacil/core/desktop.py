from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from .errors import UserError

IDS = {"imprimirfacil-bn", "imprimirfacil-color"}


def thunar_actions(remove: bool = False, path: Path | None = None) -> Path:
    path = (
        path
        or Path(os.getenv("XDG_CONFIG_HOME", str(Path.home() / ".config")))
        / "Thunar/uca.xml"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            tree = ET.parse(path)
            root = tree.getroot()
            if root.tag != "actions":
                raise ValueError("root")
        except (ET.ParseError, ValueError) as exc:
            raise UserError(
                "La configuración de Thunar no es válida; no se ha modificado."
            ) from exc
        shutil.copyfile(path, path.with_name(f"uca.xml.backup-{time.time_ns()}"))
    else:
        root = ET.Element("actions")
        tree = ET.ElementTree(root)
    for action in list(root):
        if action.findtext("unique-id") in IDS:
            root.remove(action)
    if not remove:
        for mode, title in [
            ("bn", "Imprimir en Blanco y Negro"),
            ("color", "Imprimir en Color"),
        ]:
            action = ET.SubElement(root, "action")
            for name, value in {
                "icon": "imprimirfacil",
                "name": title,
                "unique-id": f"imprimirfacil-{mode}",
                "command": f"/usr/bin/imprimirfacil-thunar {mode} %F",
                "description": "Imprimir con los ajustes predeterminados de Imprimir Fácil",
                "patterns": "*.pdf;*.PDF;*.png;*.jpg;*.jpeg;*.doc;*.docx;*.odt;*.xls;*.xlsx;*.ppt;*.pptx;*.txt",
                "startup-notify": "",
                "other-files": "",
                "image-files": "",
                "text-files": "",
            }.items():
                ET.SubElement(action, name).text = value
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    os.close(fd)
    try:
        tree.write(temporary, encoding="utf-8", xml_declaration=True)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return path


def thunar_main() -> int:
    if len(sys.argv) < 3 or sys.argv[1] not in {"bn", "color"}:
        return 2
    for name in sys.argv[2:]:
        result = subprocess.run(
            [
                "/usr/bin/imprimirfacil",
                "--" + sys.argv[1],
                "--",
                str(Path(name).resolve()),
            ],
            check=False,
        )
        if result.returncode:
            # Thunar ejecuta sin terminal: un error nunca debe desaparecer en silencio.
            try:
                subprocess.run(
                    [
                        "notify-send",
                        "Imprimir Fácil",
                        "No se pudo imprimir. Abre Imprimir Fácil y revisa la configuración.",
                    ],
                    check=False,
                )
            except FileNotFoundError:
                pass
            return result.returncode
    return 0
