from __future__ import annotations

import argparse
import fcntl
import json
import logging
import sys
import tempfile
from pathlib import Path

from imprimirfacil import __version__
from imprimirfacil.core.backend import CupsBackend, SimulatedBackend
from imprimirfacil.core.errors import UserError, friendly_error
from imprimirfacil.core.models import PrintSettings
from imprimirfacil.core.service import PendingDuplex, PrintService
from imprimirfacil.core.storage import Store, configure_logging, directory


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Imprimir Fácil · impresión local con CUPS")
    p.add_argument("archivo", nargs="?", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--bn", action="store_true", help="Imprimir en escala de grises")
    mode.add_argument("--color", action="store_true", help="Imprimir en color")
    p.add_argument("--copias", type=int, default=1)
    p.add_argument("--paginas", default="")
    p.add_argument("--cola")
    p.add_argument("--perfil")
    p.add_argument("--thunar-instalar", action="store_true")
    p.add_argument("--thunar-eliminar", action="store_true")
    p.add_argument("--listar", action="store_true", help="Listar colas")
    p.add_argument(
        "--simular",
        type=Path,
        metavar="CARPETA",
        help="Guardar trabajos en PDF, sin usar impresora",
    )
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument(
        "--gui",
        action="store_true",
        help="Abrir interfaz, sin imprimir automáticamente",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    configure_logging()
    # Bloqueo de usuario compartido por CLI y GTK; evita escrituras de historial perdidas.
    lock = (directory("state") / "app.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(
            "Imprimir Fácil está ocupado. Cierra la otra ventana o espera y reintenta.",
            file=sys.stderr,
        )
        lock.close()
        return 1
    try:
        store = Store()
        if args.thunar_instalar or args.thunar_eliminar:
            from imprimirfacil.core.desktop import thunar_actions

            thunar_actions(remove=args.thunar_eliminar)
            print("Acciones de Thunar actualizadas. Cierra y vuelve a abrir Thunar.")
            return 0
        if args.gui or (not args.bn and not args.color and not args.listar):
            from imprimirfacil.ui.app import launch

            return launch(args.archivo, args.simular, store)
        backend = SimulatedBackend(args.simular) if args.simular else CupsBackend()
        if args.listar:
            print(
                json.dumps(
                    backend.printers(), ensure_ascii=False, indent=2, default=str
                )
            )
            return 0
        if not args.archivo:
            raise UserError("Elige un archivo para imprimir.")
        settings = PrintSettings()
        if args.perfil:
            profile = store.profiles().get(args.perfil)
            if profile is None:
                raise UserError(
                    "No encuentro ese perfil. Guárdalo primero desde la aplicación."
                )
            settings = PrintSettings.from_dict(profile["settings"])
        settings.color = args.color
        settings.copies = args.copias
        settings.pages = args.paginas
        if settings.duplex:
            raise UserError("Este perfil necesita dúplex manual. Ábrelo con --gui.")
        queue = args.cola or (
            backend.QUEUE if args.simular else store.settings().get("queue")
        )
        if not queue:
            raise UserError(
                "Configura la impresora con imprimirfacil o indica --cola NOMBRE."
            )
        with tempfile.TemporaryDirectory(prefix="imprimirfacil-") as temp:
            result = PrintService(backend, store).print_document(
                args.archivo, queue, settings, Path(temp)
            )
            assert not isinstance(result, PendingDuplex)
        print(
            f"{'SIMULACIÓN: ' if args.simular else ''}Trabajo {result} enviado a {queue}."
        )
        return 0
    except Exception as exc:
        logging.getLogger("imprimirfacil").error(
            "Operación fallida: %s", type(exc).__name__
        )
        print(friendly_error(exc), file=sys.stderr)
        return 1
    finally:
        lock.close()


if __name__ == "__main__":
    raise SystemExit(main())
