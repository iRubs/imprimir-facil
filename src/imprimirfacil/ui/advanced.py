from __future__ import annotations

from dataclasses import fields

from imprimirfacil.core.models import PAPER, PrintSettings

from .widgets import Form, check, combo, entry, scroll, spin


class Advanced:
    def __init__(self):
        self.controls = {}
        form = Form()
        self.widget = scroll(form)

        def add(key, title, widget):
            self.controls[key] = form.add_field(title, widget)

        add(
            "parity",
            "Páginas",
            combo(
                [("all", "Todas"), ("odd", "Solo impares"), ("even", "Solo pares")],
                "all",
            ),
        )
        add("reverse", "Orden inverso", check("Imprimir desde el final"))
        add(
            "collate",
            "Copias intercaladas",
            check("Conservar el orden de cada copia", True),
        )
        add("duplex", "Doble cara manual", check("Imprimir en dos pasadas guiadas"))
        add(
            "flip",
            "Girar por",
            combo([("long", "Borde largo"), ("short", "Borde corto")], "long"),
        )
        add(
            "reverse_back",
            "Orden de los reversos",
            check("Invertir reversos (calibrar primero con 4 páginas)", True),
        )
        add(
            "nup",
            "Páginas por hoja",
            combo([(str(n), str(n)) for n in (1, 2, 4, 6, 9)], "1"),
        )
        add("border", "Borde", check("Dibujar borde alrededor de cada página"))
        add(
            "booklet",
            "Cuadernillo",
            check("Ordenar para doblar (requiere doble cara manual)"),
        )
        add(
            "paper",
            "Papel",
            combo(
                [
                    (key, text)
                    for key, text in zip(
                        PAPER,
                        [
                            "A4",
                            "Carta",
                            "Oficio (Legal)",
                            "A5",
                            "Foto 10 × 15 cm",
                            "Foto 13 × 18 cm",
                            "Sobre DL",
                        ],
                        strict=True,
                    )
                ],
                "A4",
            ),
        )
        add(
            "quality",
            "Calidad",
            combo(
                [
                    ("draft", "Borrador"),
                    ("normal", "Normal"),
                    ("high", "Alta"),
                    ("photo", "Foto"),
                ],
                "normal",
            ),
        )
        add(
            "media_type",
            "Tipo de papel",
            combo(
                [
                    ("plain", "Normal"),
                    ("matte", "Mate"),
                    ("glossy", "Fotográfico brillante"),
                ],
                "plain",
            ),
        )
        add(
            "borderless",
            "Sin bordes",
            check("Solo si el controlador anuncia ese tamaño; margen 0"),
        )
        add(
            "black_only",
            "Tinta",
            check("Solo negro (requiere opción explícita del controlador)"),
        )
        add(
            "scale",
            "Escala",
            combo(
                [
                    ("fit", "Ajustar"),
                    ("actual", "Tamaño real (puede recortar)"),
                    ("percent", "Porcentaje"),
                ],
                "fit",
            ),
        )
        add("percent", "Porcentaje", spin(100, 10, 400))
        add("margin_mm", "Márgenes (mm)", spin(5, 0, 40, 0.5))
        add("brightness", "Brillo de imágenes (1 = original)", spin(1, 0.1, 3, 0.1))
        add("contrast", "Contraste de imágenes (1 = original)", spin(1, 0.1, 3, 0.1))
        add("watermark", "Marca de agua (texto)", entry())
        add("watermark_image", "Marca de agua (ruta de imagen)", entry())
        add("header", "Encabezado", entry())
        add("footer", "Pie de página", entry())
        add("page_numbers", "Numeración", check("Agregar número de página"))

    def read(self, settings: PrintSettings) -> PrintSettings:
        for key, widget in self.controls.items():
            if hasattr(widget, "get_active_id"):
                value = widget.get_active_id()
                if key == "nup":
                    value = int(value)
            elif hasattr(widget, "get_value"):
                value = widget.get_value()
            elif hasattr(widget, "get_text"):
                value = widget.get_text()
            else:
                value = widget.get_active()
            setattr(settings, key, value)
        return settings

    def apply(self, settings: PrintSettings):
        for item in fields(settings):
            widget = self.controls.get(item.name)
            if widget is None:
                continue
            value = getattr(settings, item.name)
            if hasattr(widget, "set_active_id"):
                widget.set_active_id(str(value))
            elif hasattr(widget, "set_value"):
                widget.set_value(value)
            elif hasattr(widget, "set_text"):
                widget.set_text(value)
            else:
                widget.set_active(value)
