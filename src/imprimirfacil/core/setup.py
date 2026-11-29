from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from .backend import CupsBackend
from .errors import UserError
from .queues import HELPER, MARKER
from .system import distro


def dependencies() -> dict[str, bool]:
    return {
        name: shutil.which(name) is not None
        for name in (
            "lpstat",
            "lpoptions",
            "lpadmin",
            "pdfinfo",
            "pdftoppm",
            "gs",
            "soffice",
            "bwrap",
            "scanimage",
            "pkexec",
        )
    }


def discover() -> dict:
    backend = CupsBackend()
    printers = {
        name: attrs
        for name, attrs in backend.printers().items()
        if "l3250" in (name + str(attrs)).lower().replace(" ", "")
        and not attrs.get("printer-location", "").startswith(MARKER)
    }
    warnings = []
    try:
        devices = {
            uri: d
            for uri, d in backend.devices().items()
            if "l3250" in str(d).lower().replace(" ", "")
        }
    except Exception:
        devices = {}
        warnings.append(
            "CUPS no permitió explorar dispositivos. Añade la cola física con la herramienta de impresoras de XFCE y pulsa Detectar otra vez."
        )
    models = {
        k: v.get("ppd-make-and-model", k)
        for k, v in backend.connection.getPPDs().items()
        if "l3250" in str(v).lower().replace(" ", "")
    }
    return {
        "printers": printers,
        "devices": devices,
        "models": models,
        "warnings": warnings,
    }


def privileged(action: str, *args: str) -> dict:
    if not Path(HELPER).is_file():
        raise UserError(
            "Instala el paquete del sistema primero. El código fuente no eleva permisos."
        )
    if not shutil.which("pkexec"):
        raise UserError(
            "Falta polkit (pkexec). Instálalo con el administrador de paquetes."
        )
    try:
        process = subprocess.run(
            ["pkexec", HELPER, action, *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=1900,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise UserError(
            "La operación administrativa no terminó a tiempo. Comprueba el gestor de paquetes."
        ) from exc
    try:
        # apt/pacman pueden escribir antes del JSON final.
        result = json.loads(process.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise UserError(
            "No se autorizó o no se completó el cambio. Puedes reintentar."
        ) from None
    if process.returncode or "error" in result:
        raise UserError(result.get("error", "No se completó el cambio."))
    return result


def dependency_explanation(bundle: str) -> str:
    from .admin import BUNDLES

    system = distro()
    names = BUNDLES[system].get(bundle)
    if names is None:
        return "ESC/P-R se instala desde AUR como usuario normal; consulta el README."
    prefix = (
        "apt-get install"
        if system == "debian"
        else "pacman -Syu (actualiza el sistema)"
    )
    return f"Se usará {prefix}: {', '.join(names)}. Se conectará a tus repositorios y pedirá autorización."
