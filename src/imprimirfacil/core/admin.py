"""Helper privilegiado: interfaz cerrada, sin archivos ni comandos aportados por el usuario."""

from __future__ import annotations

import fcntl
import json
import os
import sys
import uuid
from pathlib import Path

from .backend import CupsBackend
from .errors import UserError, friendly_error
from .queues import MARKER, owned, plans, queue_name
from .storage import atomic_json, read_json
from .system import distro, run

BUNDLES = {
    "debian": {
        "base": [
            "cups",
            "cups-client",
            "cups-filters",
            "avahi-daemon",
            "avahi-utils",
            "ipp-usb",
            "python3-cups",
            "ghostscript",
            "poppler-utils",
        ],
        "office": [
            "bubblewrap",
            "libreoffice-writer",
            "libreoffice-calc",
            "libreoffice-impress",
        ],
        "scan": ["sane-utils"],
        "escpr": ["printer-driver-escpr"],
    },
    "arch": {
        "base": [
            "cups",
            "cups-filters",
            "avahi",
            "nss-mdns",
            "ipp-usb",
            "python-pycups",
            "ghostscript",
            "poppler",
        ],
        "office": ["bubblewrap", "libreoffice-fresh"],
        "scan": ["sane"],
    },
}


def install_bundle(bundle: str) -> dict:
    system = distro()
    packages = BUNDLES[system].get(bundle)
    if not packages:
        raise UserError(
            "Instala ESC/P-R desde AUR como usuario normal; consulta el README."
        )
    # Descargar paquetes requiere una acción explícita del usuario en el asistente.
    if system == "debian":
        run(["apt-get", "install", "-y", *packages], timeout=1200)
    else:
        # -Syu evita una actualización parcial en Arch; se explica antes de autorizar.
        run(["pacman", "-Syu", "--needed", "--noconfirm", *packages], timeout=1800)
    return {"message": "Dependencias instaladas. Vuelve a detectar la impresora."}


def setup_queues(backend: CupsBackend, source: str, registry: Path) -> dict:
    queue_name(source)
    attrs = backend.attributes(source)
    uri = attrs.get("device-uri", "")
    if not uri or uri.startswith(("file:", "smb:")):
        raise UserError("Selecciona una impresora física USB o de red compatible.")
    if "l3250" not in (
        source + str(attrs.get("printer-make-and-model", ""))
    ).lower().replace(" ", ""):
        raise UserError("Selecciona una cola de la Epson L3250, no otra impresora.")
    if attrs.get("printer-location", "").startswith(MARKER):
        raise UserError("Elige la cola física original, no una cola virtual.")
    queue_plans, skipped = plans(source, uri, backend.capabilities(source))
    records = read_json(registry, {})
    current = backend.printers()
    for plan in queue_plans:
        if plan.name in current and not owned(
            plan.name, backend.attributes(plan.name), records.get(plan.name, {})
        ):
            raise UserError(
                "Ya existe una cola ajena con ese nombre. No se ha modificado."
            )
    ppd = None
    try:
        try:
            ppd = Path(backend.connection.getPPD(source))
        except Exception:
            if not uri.startswith(("ipp://", "ipps://")):
                raise UserError(
                    "No se pudo recuperar el controlador original. Reinstala la cola física."
                ) from None
        for plan in queue_plans:
            token = records.get(plan.name, {}).get("token") or uuid.uuid4().hex
            args = [
                "lpadmin",
                "-h",
                "localhost",
                "-p",
                plan.name,
                "-E",
                "-v",
                uri,
                "-D",
                plan.description,
                "-L",
                MARKER + token,
                "-o",
                "printer-is-shared=false",
            ]
            args += ["-P", str(ppd)] if ppd else ["-m", "everywhere"]
            run(args)
            records[plan.name] = {
                "token": token,
                "uri": uri,
                "source": source,
                "verified": False,
            }
            atomic_json(
                registry, records
            )  # Recuperable incluso si falla el siguiente paso.
            options = ["lpadmin", "-h", "localhost", "-p", plan.name]
            for key, value in plan.options.items():
                options += ["-o", f"{key}={value}"]
            run(options)
            defaults = backend.capabilities(plan.name).defaults
            check_attrs = backend.attributes(plan.name)
            for key, value in plan.options.items():
                actual = check_attrs.get(key + "-default", defaults.get(key))
                if str(actual) != value:
                    raise UserError(
                        "CUPS no conservó una opción de la cola. Revisa el controlador y pulsa Reparar."
                    )
            records[plan.name]["verified"] = True
            atomic_json(registry, records)
    finally:
        if ppd:
            ppd.unlink(missing_ok=True)
    return {
        "message": "Colas configuradas; verifica B/N con una página de prueba desde el navegador.",
        "created": [p.name for p in queue_plans],
        "skipped": skipped,
    }


def remove_queues(backend: CupsBackend, registry: Path) -> dict:
    records = read_json(registry, {})
    printers = backend.printers()
    # No eliminar colas con trabajos: lpadmin -x también cancelaría esos trabajos.
    jobs = backend.connection.getJobs(which_jobs="not-completed", my_jobs=False)
    for name, record in list(records.items()):
        if name not in printers:
            del records[name]
            continue
        if not owned(name, backend.attributes(name), record):
            raise UserError("Una cola cambió fuera de la aplicación. No se eliminará.")
        if any(
            j.get("job-printer-uri", "").rsplit("/", 1)[-1] == name
            for j in jobs.values()
        ):
            raise UserError(
                "Hay trabajos pendientes. Termínalos antes de eliminar las colas."
            )
    for name in list(records):
        run(["lpadmin", "-h", "localhost", "-x", name])
        del records[name]
        atomic_json(registry, records)
    atomic_json(registry, records)
    return {
        "message": "Se eliminaron únicamente las colas registradas por Imprimir Fácil."
    }


def add_device(backend: CupsBackend, uri: str, model: str) -> dict:
    devices = backend.devices()
    if uri not in devices:
        raise UserError(
            "Ese dispositivo ya no está detectado. Pulsa Detectar otra vez."
        )
    data = devices[uri]
    if "l3250" not in str(data).lower().replace(" ", ""):
        raise UserError("El dispositivo no se identifica como Epson L3250.")
    if model == "everywhere":
        # No asumir IPP a partir de un puerto socket/USB o de cualquier DNS-SD.
        if not uri.startswith(("ipp://", "ipps://")) and "._ipp" not in uri:
            raise UserError(
                "Ese dispositivo no anuncia IPP. Instala ESC/P-R y vuelve a detectar."
            )
    else:
        available = backend.connection.getPPDs()
        if model not in available or "l3250" not in str(
            available[model]
        ).lower().replace(" ", ""):
            raise UserError("El controlador elegido no anuncia la L3250.")
    name = "Epson-L3250-IF-Base"
    if name in backend.printers():
        raise UserError(
            "Ya existe Epson-L3250-IF-Base. Selecciónala; no se sobrescribirá."
        )
    run(
        [
            "lpadmin",
            "-h",
            "localhost",
            "-p",
            name,
            "-E",
            "-v",
            uri,
            "-m",
            model,
            "-D",
            "Epson L3250 (física)",
            "-o",
            "printer-is-shared=false",
        ]
    )
    return {
        "message": "Impresora física añadida. Detecta de nuevo y crea las colas.",
        "queue": name,
    }


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if os.geteuid() != 0:
            raise UserError(
                "Usa el asistente de Imprimir Fácil para solicitar autorización."
            )
        # Cualquier ejecutable resuelto por nombre proviene de directorios del sistema.
        os.environ.clear()
        os.environ.update(
            {
                "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
                "LC_ALL": "C.UTF-8",
                "HOME": "/root",
            }
        )
        root = Path("/var/lib/imprimirfacil")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (root / "admin.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            registry = root / "queues.json"
            if len(args) == 2 and args[0] == "install":
                result = install_bundle(args[1])
            elif args == ["services"]:
                run(
                    [
                        "systemctl",
                        "enable",
                        "--now",
                        "cups.service",
                        "avahi-daemon.service",
                    ]
                )
                result = {"message": "CUPS y detección de red activados."}
            elif len(args) == 2 and args[0] == "queues":
                result = setup_queues(CupsBackend(), args[1], registry)
            elif args == ["remove"]:
                result = remove_queues(CupsBackend(), registry)
            elif len(args) == 3 and args[0] == "add":
                result = add_device(CupsBackend(), args[1], args[2])
            else:
                raise UserError("Acción administrativa no válida.")
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"error": friendly_error(exc)}, ensure_ascii=False))
        return 1
