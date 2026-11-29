from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields
from typing import Any

from .errors import UserError

PAPER = {
    "A4": (595.28, 841.89),
    "Letter": (612.0, 792.0),
    "Legal": (612.0, 1008.0),
    "A5": (419.53, 595.28),
    "10x15": (283.46, 425.20),
    "13x18": (368.50, 510.24),
    "DL": (311.81, 623.62),
}


@dataclass
class PrintSettings:
    color: bool = False
    copies: int = 1
    pages: str = ""
    parity: str = "all"
    reverse: bool = False
    collate: bool = True
    orientation: str = "portrait"
    paper: str = "A4"
    quality: str = "normal"
    media_type: str = "plain"
    black_only: bool = False
    borderless: bool = False
    nup: int = 1
    border: bool = False
    booklet: bool = False
    duplex: bool = False
    flip: str = "long"
    reverse_back: bool = True
    scale: str = "fit"
    percent: float = 100.0
    margin_mm: float = 5.0
    brightness: float = 1.0
    contrast: float = 1.0
    watermark: str = ""
    watermark_image: str = ""
    header: str = ""
    footer: str = ""
    page_numbers: bool = False

    def validate(self) -> None:
        defaults = PrintSettings()
        for f in fields(self):
            value, default = getattr(self, f.name), getattr(defaults, f.name)
            if isinstance(default, bool):
                valid = type(value) is bool
            elif isinstance(default, (int, float)):
                valid = (
                    type(value) in (int, float)
                    and math.isfinite(value)
                    and (not isinstance(default, int) or isinstance(value, int))
                )
            else:
                valid = isinstance(value, str) and len(value) <= 2000
            if not valid:
                raise UserError(f"El valor de «{f.name}» no es válido.")
        if not 1 <= self.copies <= 999:
            raise UserError("Elige entre 1 y 999 copias.")
        allowed = {
            "parity": {"all", "odd", "even"},
            "orientation": {"portrait", "landscape"},
            "paper": set(PAPER),
            "quality": {"draft", "normal", "high", "photo"},
            "media_type": {"plain", "matte", "glossy"},
            "nup": {1, 2, 4, 6, 9},
            "flip": {"long", "short"},
            "scale": {"fit", "actual", "percent"},
        }
        if any(getattr(self, key) not in values for key, values in allowed.items()):
            raise UserError("Hay una opción de impresión no válida. Revisa el perfil.")
        if not 10 <= self.percent <= 400 or not 0 <= self.margin_mm <= 40:
            raise UserError("Usa escala entre 10 y 400 % y márgenes entre 0 y 40 mm.")
        if not all(0.1 <= n <= 3 for n in (self.brightness, self.contrast)):
            raise UserError("Brillo y contraste deben estar entre 0.1 y 3.")
        if self.color and self.black_only:
            raise UserError(
                "Solo negro requiere elegir Blanco y Negro en la pantalla principal."
            )
        if self.duplex and self.copies != 1:
            raise UserError(
                "En dúplex manual imprime una copia por vez para conservar el orden."
            )
        if self.booklet and not self.duplex:
            raise UserError("Activa dúplex manual para imprimir un cuadernillo.")
        if self.borderless and self.margin_mm != 0:
            raise UserError("Para imprimir sin bordes establece márgenes de 0 mm.")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PrintSettings:
        if not isinstance(data, dict) or set(data) - {f.name for f in fields(cls)}:
            raise UserError("El perfil tiene opciones desconocidas.")
        result = cls(**data)
        result.validate()
        return result

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
