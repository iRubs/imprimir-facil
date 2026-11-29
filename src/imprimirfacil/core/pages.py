from __future__ import annotations

import re

from .errors import UserError


def page_range(
    spec: str, count: int, parity: str = "all", reverse: bool = False
) -> list[int]:
    """Páginas base 1. Orden ascendente, sin duplicados; límites estrictos."""
    if count < 1 or parity not in {"all", "odd", "even"}:
        raise UserError("El documento o la selección de páginas no es válido.")
    pages: set[int] = set()
    if not spec.strip():
        pages.update(range(1, count + 1))
    else:
        for item in spec.split(","):
            match = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", item)
            if not match:
                raise UserError("Escribe páginas como 1-3,5,8-10.")
            start = int(match[1])
            end = int(match[2] or start)
            if not 1 <= start <= end <= count:
                raise UserError(f"Elige páginas entre 1 y {count}, en orden creciente.")
            pages.update(range(start, end + 1))
    result = sorted(
        (p for p in pages if parity == "all" or p % 2 == (parity == "odd")),
        reverse=reverse,
    )
    if not result:
        raise UserError("La selección no contiene páginas.")
    return result


def reorder_range(spec: str, count: int) -> list[int]:
    """Lista explícita: permite repetir y cambiar orden para herramientas PDF."""
    try:
        result = [int(p.strip()) for p in spec.split(",")]
    except ValueError as exc:
        raise UserError("Escribe el nuevo orden, por ejemplo 3,1,2.") from exc
    if not result or any(not 1 <= p <= count for p in result):
        raise UserError(f"Elige páginas entre 1 y {count}.")
    return result


def duplex_order(count: int, reverse_back: bool = True) -> tuple[list[int], list[int]]:
    """Incluye reverso en blanco en PDF antes de esta operación si es impar."""
    if count % 2:
        raise UserError("Falta agregar la última cara en blanco para el dúplex.")
    front = list(range(1, count + 1, 2))
    back = list(range(2, count + 1, 2))
    return front, list(reversed(back)) if reverse_back else back


def booklet_order(count: int) -> list[int | None]:
    """Caras consecutivas: [última, primera], [segunda, penúltima], etc."""
    total = ((count + 3) // 4) * 4
    result: list[int | None] = []
    for sheet in range(total // 4):
        result.extend(
            [total - 2 * sheet, 1 + 2 * sheet, 2 + 2 * sheet, total - 1 - 2 * sheet]
        )
    return [p if p <= count else None for p in result]
