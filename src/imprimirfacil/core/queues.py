from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from .capabilities import Capabilities
from .errors import UserError

PREFIX = "IF-L3250-"
MARKER = "imprimirfacil:v1:"
HELPER = "/usr/lib/imprimirfacil/admin-helper"


def queue_name(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", name) or name.startswith("-"):
        raise UserError("El nombre de la cola no es válido para este asistente.")
    return name


@dataclass
class QueuePlan:
    name: str
    description: str
    options: dict[str, str]


def plans(
    source: str, uri: str, caps: Capabilities, label: str = "Epson L3250"
) -> tuple[list[QueuePlan], list[str]]:
    queue_name(source)
    suffix = hashlib.sha256(uri.encode()).hexdigest()[:8]
    result = []
    skipped = []
    for mode, description, color, quality, media in [
        ("BN", "Blanco y Negro", False, "normal", "plain"),
        ("Color", "Color", True, "normal", "plain"),
        ("Borrador", "Borrador B/N (ahorro de tinta)", False, "draft", "plain"),
        ("Fotos", "Fotos", True, "photo", "glossy"),
    ]:
        try:
            options = caps.color(color)
            options.update(caps.rendering(quality, media))
            result.append(
                QueuePlan(
                    f"{PREFIX}{suffix}-{mode}", f"{label} – {description}", options
                )
            )
        except UserError as exc:
            skipped.append(f"{description}: {exc}")
    return result, skipped


def owned(name: str, attrs: dict, record: dict) -> bool:
    """Registro root + marca + URI coinciden. El prefijo por sí solo nunca autoriza borrar."""
    return (
        name.startswith(PREFIX)
        and attrs.get("printer-location") == MARKER + record.get("token", "")
        and attrs.get("device-uri") == record.get("uri")
        and bool(record.get("token"))
    )
