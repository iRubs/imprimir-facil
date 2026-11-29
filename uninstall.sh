#!/bin/sh
set -eu
if [ "$(id -u)" = 0 ]; then
    echo 'Ejecuta este script como usuario normal.' >&2
    exit 1
fi
if [ "${1:-}" = --remove-queues ]; then
    pkexec /usr/lib/imprimirfacil/admin-helper remove
fi
if command -v imprimirfacil >/dev/null; then
    imprimirfacil --thunar-eliminar
fi
. /etc/os-release
case " $ID ${ID_LIKE:-} " in
    *arch*|*manjaro*) pkexec /usr/bin/pacman -R imprimirfacil ;;
    *debian*|*ubuntu*|*linuxmint*) pkexec /usr/bin/apt-get remove imprimirfacil ;;
    *) echo 'Retira el paquete con el administrador de tu distribución.' >&2; exit 1 ;;
esac
echo 'Se conservaron configuración e historial personales. Consulta README.md para borrarlos.'
echo 'Si no usaste --remove-queues, las colas de CUPS permanecen disponibles.'
