from __future__ import annotations

import logging
import os
import shutil
import subprocess
from pathlib import Path

from .errors import UserError

LOG = logging.getLogger(__name__)


def run(args: list[str], *, timeout: int = 120, cwd: Path | None = None) -> str:
    """Sin intérprete de shell, stdin cerrado y tiempo limitado."""
    if not args or not shutil.which(args[0]):
        raise UserError(
            f"Falta la herramienta «{args[0]}». Abre Configurar para instalarla."
        )
    try:
        result = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            cwd=cwd,
            env={**os.environ, "LC_ALL": "C.UTF-8"},
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise UserError(
            "La operación tardó demasiado. Comprueba la conexión o prueba un archivo menor."
        ) from exc
    if result.returncode:
        # No registrar contenido del documento, URI, rutas ni stderr potencialmente privado.
        LOG.warning(
            "Herramienta %s terminó con %s", Path(args[0]).name, result.returncode
        )
        raise UserError(
            f"«{Path(args[0]).name}» no pudo completar la operación. "
            "Comprueba el archivo y las dependencias en Configurar."
        )
    return result.stdout


def local_file(path: str | Path) -> Path:
    result = Path(path).expanduser().resolve()
    if not result.is_file():
        raise UserError("No encuentro ese archivo. Vuelve a elegirlo.")
    if not os.access(result, os.R_OK):
        raise UserError("No puedo leer ese archivo. Revisa sus permisos.")
    return result


def distro(path: Path = Path("/etc/os-release")) -> str:
    values = {}
    for line in path.read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep:
            values[key] = value.strip("\"'")
    names = (values.get("ID", "") + " " + values.get("ID_LIKE", "")).split()
    if any(name in names for name in ("arch", "manjaro")):
        return "arch"
    if any(name in names for name in ("debian", "ubuntu", "linuxmint")):
        return "debian"
    raise UserError(
        "Esta distribución necesita instalación manual. Consulta el README."
    )
