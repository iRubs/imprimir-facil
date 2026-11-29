"""Errores que se pueden mostrar sin exponer mensajes del controlador."""

import gettext


class UserError(Exception):
    """Mensaje y solución para una persona sin conocimientos técnicos."""

    def __init__(self, message: str):
        super().__init__(gettext.gettext(message))


def friendly_error(error: Exception) -> str:
    if isinstance(error, UserError):
        return str(error)
    if isinstance(error, PermissionError):
        return "No tienes permiso. Solicita ayuda al administrador y vuelve a intentar."
    if isinstance(error, FileNotFoundError):
        return "No se encontró el archivo o una herramienta necesaria. Abre Configurar."
    return (
        "No se pudo terminar la operación. Reintenta; si continúa, crea un informe "
        "de diagnóstico desde Configurar."
    )
