from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .errors import UserError
from .models import PrintSettings


def normalized(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


@dataclass
class Capabilities:
    # Los nombres y valores enviados salen siempre de lo que anuncia el controlador.
    choices: dict[str, dict[str, str]] = field(default_factory=dict)
    defaults: dict[str, str] = field(default_factory=dict)

    @classmethod
    def discover(cls, listing: str, attrs: dict[str, Any]) -> Capabilities:
        result = cls()
        for line in listing.splitlines():
            match = re.match(r"^([^/\s:]+)(?:/[^:]*)?:\s*(.*)$", line)
            if not match:
                continue
            key, values = match.groups()
            result.choices[key] = {}
            for token in values.split():
                value = token.lstrip("*")
                result.choices[key][value] = value
                if token.startswith("*"):
                    result.defaults[key] = value
        for name in (
            "print-color-mode",
            "print-quality",
            "media",
            "media-type",
            "printer-resolution",
        ):
            values = attrs.get(name + "-supported", [])
            if not isinstance(values, (list, tuple)):
                values = [values]
            if values:
                result.choices[name] = {str(v): str(v) for v in values}
                if name + "-default" in attrs:
                    result.defaults[name] = str(attrs[name + "-default"])
        return result

    def match(self, keys: tuple[str, ...], values: tuple[str, ...]) -> dict[str, str]:
        for key_alias in keys:
            for key, choices in self.choices.items():
                if normalized(key) != normalized(key_alias):
                    continue
                for alias in values:
                    for value, label in choices.items():
                        if normalized(alias) in (normalized(value), normalized(label)):
                            return {key: value}
        return {}

    def color(self, color: bool, black_only: bool = False) -> dict[str, str]:
        if black_only:
            values = ("black-only", "blackonly", "black", "blackink", "blackinkonly")
        elif color:
            values = ("color", "rgb", "cmyk", "srgb", "colorfull")
        else:
            values = (
                "monochrome",
                "gray",
                "grayscale",
                "grey",
                "mono",
                "blackandwhite",
            )
        keys = ("print-color-mode", "ColorModel", "ColorMode", "Ink", "InkType")
        found = {}
        for key in keys:
            found.update(self.match((key,), values))
        if black_only and found:
            for key in keys:
                mono = self.match(
                    (key,), ("monochrome", "gray", "grayscale", "mono", "blackandwhite")
                )
                for name, value in mono.items():
                    found.setdefault(name, value)
        if not found:
            mode = "solo tinta negra" if black_only else ("color" if color else "B/N")
            raise UserError(
                f"El controlador no anuncia una opción verificable para {mode}. "
                "Configura un controlador compatible antes de continuar."
            )
        return found

    def quality(self, quality: str) -> dict[str, str]:
        values = {
            "draft": ("3", "draft", "economy", "fast", "plain draft"),
            "normal": ("4", "normal", "standard", "plain normal"),
            "high": ("5", "high", "best", "fine", "plain high"),
            "photo": ("5", "photo", "best", "high", "photohigh", "PGPHOTO_HIGH"),
        }[quality]
        found = self.match(
            ("print-quality", "Quality", "PrintQuality", "EpsonQuality"), values
        )
        # Muchos ESC/P-R integran la calidad y el papel en MediaType, no en Quality.
        if not found and quality != "normal":
            found = self.match(("MediaType",), values)
        return found

    def paper(self, paper: str, borderless: bool = False) -> dict[str, str]:
        aliases = {
            "A4": ("A4", "iso_a4_210x297mm"),
            "Letter": ("Letter", "na_letter_8.5x11in"),
            "Legal": ("Legal", "na_legal_8.5x14in"),
            "A5": ("A5", "iso_a5_148x210mm"),
            "10x15": ("4x6", "Postcard", "na_index-4x6_4x6in", "oe_photo-l_100x150mm"),
            "13x18": ("5x7", "na_5x7_5x7in", "oe_photo-2l_127x178mm"),
            "DL": ("EnvDL", "iso_dl_110x220mm"),
        }[paper]
        if borderless:
            aliases = tuple(
                v + suffix
                for v in aliases
                for suffix in (".Borderless", "Borderless", "_borderless")
            )
        found = self.match(("media", "PageSize"), aliases)
        if not found:
            label = " sin bordes" if borderless else ""
            raise UserError(
                f"El controlador no anuncia papel {paper}{label}. Elige otro tamaño."
            )
        return found

    def media(self, media: str) -> dict[str, str]:
        values = {
            "plain": (
                "stationery",
                "plain",
                "PlainPaper",
                "PLAIN_NORMAL",
                "PLAIN_HIGH",
            ),
            "matte": ("photographic-matte", "matte", "MATTE", "MATTE_HIGH"),
            "glossy": (
                "photographic-glossy",
                "glossy",
                "photopaper",
                "PGPHOTO",
                "PGPHOTO_HIGH",
                "PHOTO_HIGH",
            ),
        }[media]
        return self.match(("media-type", "MediaType"), values)

    def rendering(self, quality: str, media_type: str) -> dict[str, str]:
        quality_options = self.quality(quality)
        media_options = self.media(media_type)
        if quality != "normal" and not quality_options:
            raise UserError("El controlador no anuncia esa calidad. Elige Normal.")
        if media_type != "plain" and not media_options:
            raise UserError("El controlador no anuncia ese tipo de papel.")
        if (
            quality_options.keys() & media_options.keys()
            and quality_options != media_options
        ):
            prefixes = {
                "plain": ("PLAIN", "PlainPaper"),
                "matte": ("MATTE", "PMMATTE"),
                "glossy": ("PGPHOTO", "PHOTO", "Glossy"),
            }[media_type]
            suffixes = {
                "draft": ("DRAFT", "FAST"),
                "normal": ("NORMAL", "STANDARD"),
                "high": ("HIGH", "BEST"),
                "photo": ("HIGH", "BEST", "PHOTO"),
            }[quality]
            combined = self.match(
                ("MediaType",), tuple(a + "_" + b for a in prefixes for b in suffixes)
            )
            if not combined:
                raise UserError(
                    "No se anuncia esa combinación de calidad y papel. Prueba Normal."
                )
            return combined
        return {**quality_options, **media_options}

    def job_options(self, settings: PrintSettings) -> dict[str, str]:
        settings.validate()
        options = self.color(settings.color, settings.black_only)
        options.update(self.paper(settings.paper, settings.borderless))
        options.update(self.rendering(settings.quality, settings.media_type))
        options.update(
            {
                "copies": str(settings.copies),
                "Collate": "True" if settings.collate else "False",
                "sides": "one-sided",
                "outputorder": "normal",
                "orientation-requested": (
                    "4"
                    if settings.orientation == "landscape" or settings.booklet
                    else "3"
                ),
                "number-up": "1",  # La imposición ya está materializada en el PDF.
                "print-scaling": "none",
            }
        )
        return options
