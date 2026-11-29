from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any, Protocol

from .capabilities import Capabilities
from .errors import UserError
from .storage import atomic_json, read_json
from .system import local_file, run


class Backend(Protocol):
    def printers(self) -> dict[str, dict]: ...
    def attributes(self, queue: str) -> dict: ...
    def capabilities(self, queue: str) -> Capabilities: ...
    def submit(self, queue: str, pdf: Path, options: dict[str, str]) -> int: ...
    def jobs(self, completed: bool = False) -> dict[int, dict]: ...
    def job(self, job: int) -> dict: ...
    def action(self, job: int, action: str) -> None: ...


class CupsBackend:
    def __init__(self) -> None:
        try:
            import cups

            # Servidor local explícito: no respeta CUPS_SERVER remoto del entorno.
            cups.setServer("localhost")
            self.connection = cups.Connection(host="localhost")
        except ImportError as exc:
            raise UserError(
                "Falta python-cups. Abre Configurar para ver las dependencias."
            ) from exc
        except Exception as exc:
            raise UserError(
                "No puedo conectar con el servicio de impresión. Abre Configurar y activa CUPS."
            ) from exc

    def printers(self) -> dict[str, dict]:
        return self.connection.getPrinters()

    def attributes(self, queue: str) -> dict:
        return self.connection.getPrinterAttributes(name=queue)

    def capabilities(self, queue: str) -> Capabilities:
        attrs = self.attributes(queue)
        try:
            listing = run(["lpoptions", "-h", "localhost", "-p", queue, "-l"])
        except UserError:
            if "print-color-mode-supported" not in attrs:
                raise
            listing = ""  # Destino IPP sin PPD: usar atributos anunciados, no inventar opciones.
        return Capabilities.discover(listing, attrs)

    def submit(self, queue: str, pdf: Path, options: dict[str, str]) -> int:
        if queue not in self.printers():
            raise UserError("La impresora elegida ya no existe. Selecciónala de nuevo.")
        attrs = self.attributes(queue)
        if not attrs.get("printer-is-accepting-jobs", True):
            raise UserError(
                "La cola no acepta trabajos. Reanúdala en la configuración de impresoras."
            )
        try:
            return self.connection.printFile(
                queue, str(local_file(pdf)), "Imprimir Fácil", options
            )
        except Exception as exc:
            raise UserError(
                "No se pudo enviar el trabajo. Comprueba CUPS y la impresora; luego reintenta."
            ) from exc

    def jobs(self, completed: bool = False) -> dict[int, dict]:
        return self.connection.getJobs(
            which_jobs="all" if completed else "not-completed", my_jobs=True
        )

    def job(self, job: int) -> dict:
        return self.connection.getJobAttributes(job)

    def action(self, job: int, action: str) -> None:
        if action == "cancel":
            self.connection.cancelJob(job)
        elif action == "hold":
            run(["lp", "-h", "localhost", "-i", str(job), "-H", "hold"])
        elif action == "release":
            run(["lp", "-h", "localhost", "-i", str(job), "-H", "resume"])
        elif action == "first":
            run(["lp", "-h", "localhost", "-i", str(job), "-o", "job-priority=100"])
        else:
            raise UserError("Acción de trabajo desconocida.")

    def devices(self) -> dict:
        return self.connection.getDevices(timeout=5)


class SimulatedBackend:
    """Backend persistente para integración. Conserva cada PDF y las opciones enviadas."""

    QUEUE = "Simulada-L3250"

    def __init__(self, folder: Path):
        self.folder = folder.resolve()
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)

    def printers(self) -> dict[str, dict]:
        return {self.QUEUE: self.attributes(self.QUEUE)}

    def attributes(self, queue: str) -> dict:
        if queue != self.QUEUE:
            raise UserError("En simulación elige Simulada-L3250.")
        return {
            "printer-info": "SIMULACIÓN · no imprime en papel",
            "device-uri": "file:///simulation",
            "printer-state": 3,
            "printer-state-reasons": ["none"],
            "print-color-mode-supported": ["monochrome", "color"],
            "print-quality-supported": [3, 4, 5],
            "media-supported": ["A4", "Letter", "Legal", "A5", "4x6", "5x7", "EnvDL"],
            "media-type-supported": [
                "stationery",
                "photographic-matte",
                "photographic-glossy",
            ],
        }

    def capabilities(self, queue: str) -> Capabilities:
        return Capabilities.discover("", self.attributes(queue))

    def submit(self, queue: str, pdf: Path, options: dict[str, str]) -> int:
        self.attributes(queue)
        records = self.jobs(True)
        job = max(records, default=0) + 1
        shutil.copyfile(local_file(pdf), self.folder / f"job-{job}.pdf")
        records[job] = {
            "job-id": job,
            "job-state": 9,
            "job-name": "Imprimir Fácil (simulación)",
            "job-printer-uri": f"ipp://localhost/printers/{queue}",
            "options": options,
            "time-at-creation": int(time.time()),
        }
        atomic_json(self.folder / "jobs.json", records)
        return job

    def jobs(self, completed: bool = False) -> dict[int, dict]:
        records = {
            int(k): v for k, v in read_json(self.folder / "jobs.json", {}).items()
        }
        return (
            records
            if completed
            else {k: v for k, v in records.items() if v["job-state"] < 7}
        )

    def job(self, job: int) -> dict:
        try:
            return self.jobs(True)[job]
        except KeyError as exc:
            raise UserError("Ese trabajo ya no está disponible.") from exc

    def action(self, job: int, action: str) -> None:
        records = self.jobs(True)
        if job not in records:
            raise UserError("Ese trabajo ya no está disponible.")
        if action not in {"cancel", "hold", "release", "first"}:
            raise UserError("Acción desconocida.")
        if records[job]["job-state"] >= 7:
            raise UserError("El trabajo ya terminó. Elige uno pendiente.")
        if action == "first":
            records[job]["job-priority"] = 100
        else:
            records[job]["job-state"] = {"cancel": 7, "hold": 4, "release": 3}[action]
        atomic_json(self.folder / "jobs.json", records)


def printer_status(attrs: dict[str, Any]) -> str:
    reasons = " ".join(attrs.get("printer-state-reasons", []))
    if "offline" in reasons or "connecting-to-device" in reasons:
        return "No responde. Enciende la impresora y comprueba el cable o Wi-Fi."
    if "media-empty" in reasons:
        return "Sin papel. Coloca papel y reintenta."
    if "media-jam" in reasons:
        return "Papel atascado. Retíralo siguiendo el manual de Epson."
    if "marker-supply-low" in reasons or "toner-low" in reasons:
        return "Tinta baja. Revisa visualmente los tanques."
    state = attrs.get("printer-state", 0)
    return {
        3: "Disponible en CUPS · comprueba que esté encendida",
        4: "Imprimiendo",
        5: "Cola detenida. Abre la configuración de impresoras para reanudarla.",
    }.get(state, "Estado no disponible. Comprueba la impresora.")


def ink_status(attrs: dict[str, Any]) -> str:
    levels = attrs.get("marker-levels", [])
    names = attrs.get("marker-names", [])
    if not isinstance(levels, (tuple, list)):
        levels = [levels]
    if not isinstance(names, (tuple, list)):
        names = [names]
    result = [
        f"{name}: {value}%"
        for name, value in zip(names, levels, strict=False)
        if isinstance(value, int) and 0 <= value <= 100
    ]
    return (
        " · ".join(result)
        or "Tinta: el controlador no informa niveles; revisa los tanques."
    )
