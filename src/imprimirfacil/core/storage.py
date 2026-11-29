from __future__ import annotations

import json
import logging
import os
import shutil
import tempfile
import time
import uuid
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from .errors import UserError
from .models import PrintSettings


def directory(kind: str) -> Path:
    env, fallback = {
        "config": ("XDG_CONFIG_HOME", ".config"),
        "state": ("XDG_STATE_HOME", ".local/state"),
        "cache": ("XDG_CACHE_HOME", ".cache"),
    }[kind]
    path = Path(os.environ.get(env, str(Path.home() / fallback))) / "imprimirfacil"
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".json-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise UserError(
            "Hay una configuración dañada. Conserva una copia y restáurala desde el README."
        ) from exc


class Store:
    """Un escritor por aplicación: GTK serializa tareas; CLI usa bloqueo externo."""

    def __init__(self, config: Path | None = None, state: Path | None = None):
        self.config = config or directory("config")
        self.state = state or directory("state")
        self.config.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)

    def settings(self) -> dict:
        data = read_json(self.config / "config.json", {})
        if not isinstance(data, dict):
            raise UserError("La configuración no es válida. Consulta el README.")
        return data

    def update(self, **values: Any) -> None:
        atomic_json(self.config / "config.json", {**self.settings(), **values})

    def profiles(self) -> dict:
        return read_json(self.config / "profiles.json", {})

    def save_profile(self, name: str, settings: PrintSettings, favorite: bool) -> None:
        name = name.strip()
        if not name or len(name) > 80:
            raise UserError("Escribe un nombre de perfil de hasta 80 letras.")
        settings.validate()
        profiles = self.profiles()
        profiles[name] = {"settings": settings.to_dict(), "favorite": favorite}
        atomic_json(self.config / "profiles.json", profiles)

    def history(self) -> list[dict]:
        return read_json(self.state / "history.json", [])

    def record(
        self, pdf: Path, settings: PrintSettings, queue: str, job: int, pages: int
    ) -> None:
        cache = self.state / "documents"
        cache.mkdir(mode=0o700, exist_ok=True)
        token = uuid.uuid4().hex
        target = cache / f"{token}.pdf"
        shutil.copyfile(pdf, target)
        target.chmod(0o600)
        records = self.history()
        records.insert(
            0,
            {
                "id": token,
                "time": time.time(),
                "queue": queue,
                "job": job,
                "pages": pages,
                "color": settings.color,
                "copies": settings.copies,
                "settings": settings.to_dict(),
            },
        )
        atomic_json(self.state / "history.json", records[:20])
        retained = {r["id"] + ".pdf" for r in records[:20]}
        for old in cache.glob("*.pdf"):
            if old.name not in retained:
                old.unlink()

    def archived(self, record: dict) -> Path:
        token = record.get("id", "")
        if len(token) != 32 or any(c not in "0123456789abcdef" for c in token):
            raise UserError("La referencia del historial no es válida.")
        path = self.state / "documents" / f"{token}.pdf"
        if not path.is_file():
            raise UserError(
                "Ya no está la copia del historial. Abre el documento original."
            )
        return path

    def clear_history(self) -> None:
        atomic_json(self.state / "history.json", [])
        shutil.rmtree(self.state / "documents", ignore_errors=True)


def configure_logging() -> None:
    logger = logging.getLogger("imprimirfacil")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = RotatingFileHandler(
            directory("state") / "app.log",
            maxBytes=512_000,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
