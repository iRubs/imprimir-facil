from __future__ import annotations

import json
import re
import shutil
import tarfile
import tempfile
from pathlib import Path

from . import system
from .documents import image_pdf
from .errors import UserError
from .storage import Store


def diagnostics(target: Path, store: Store) -> Path:
    from imprimirfacil import __version__

    with tempfile.TemporaryDirectory(prefix="imprimirfacil-report-") as temp:
        work = Path(temp)
        (work / "version.txt").write_text(
            f"Imprimir Fácil {__version__}\n", encoding="utf-8"
        )
        for name, args in {
            "cups-version.txt": ["cups-config", "--version"],
            "lpstat.txt": ["lpstat", "-h", "localhost", "-t"],
            "drivers.txt": ["lpstat", "-h", "localhost", "-l", "-p"],
        }.items():
            try:
                content = system.run(args, timeout=15)
            except UserError as exc:
                content = str(exc)
            # URI y ruta de usuario fuera del informe exportable.
            content = re.sub(
                r"\b(?:ipp|ipps|usb|socket|dnssd|smb)://\S+",
                "[dispositivo oculto]",
                content,
            )
            content = content.replace(str(Path.home()), "[carpeta personal]")
            (work / name).write_text(content, encoding="utf-8")
        try:
            from .backend import CupsBackend

            backend = CupsBackend()
            drivers = {
                name: backend.attributes(name).get(
                    "printer-make-and-model", "No disponible"
                )
                for name in backend.printers()
            }
        except Exception:
            drivers = {"estado": "CUPS no disponible"}
        (work / "models.json").write_text(
            json.dumps(drivers, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        log = store.state / "app.log"
        if log.exists():
            shutil.copyfile(log, work / "app.log")
        with tarfile.open(target, "w:gz") as archive:
            for path in work.iterdir():
                archive.add(path, arcname=path.name)
    return target


def scanners() -> dict[str, str]:
    output = system.run(["scanimage", "-f", "%d|%v %m%n", "-L"], timeout=30)
    return dict(line.split("|", 1) for line in output.splitlines() if "|" in line)


def scan(device: str, target: Path, color: bool = False, pdf: bool = True) -> Path:
    if device not in scanners():
        raise UserError("No encuentro el escáner. Enciéndelo y vuelve a detectar.")
    help_text = system.run(["scanimage", "--device-name", device, "--help"], timeout=30)
    match = re.search(r"--mode\s+([^\n]+)", help_text)
    modes = match[1].split()[0].split("|") if match else []
    desired = ("Color",) if color else ("Gray", "Grayscale", "Lineart")
    mode = next((m for m in desired if m in modes), None)
    if mode is None:
        raise UserError(
            "El escáner no anuncia ese modo. Usa la aplicación de escaneo de Epson."
        )
    with tempfile.TemporaryDirectory(prefix="imprimirfacil-scan-") as temp:
        image = Path(temp) / "scan.png"
        # --output-file de SANE evita acumular el flujo binario en memoria.
        system.run(
            [
                "scanimage",
                "--device-name",
                device,
                "--mode",
                mode,
                "--format=png",
                "--output-file",
                str(image),
            ],
            timeout=300,
        )
        if pdf:
            image_pdf([image], target)
        elif target.suffix.lower() in {".jpg", ".jpeg"}:
            from PIL import Image

            with Image.open(image) as im:
                im.convert("RGB").save(target, "JPEG", quality=95)
        else:
            shutil.copyfile(image, target)
    return target
