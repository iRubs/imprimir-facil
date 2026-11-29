#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
if [ "$(id -u)" = 0 ]; then
    echo 'Ejecuta este instalador como usuario normal; pedirá autorización para el gestor de paquetes.' >&2
    exit 1
fi
. /etc/os-release
case " $ID ${ID_LIKE:-} " in
    *arch*|*manjaro*)
        command -v makepkg >/dev/null || { echo 'Instala base-devel y vuelve a intentar.' >&2; exit 1; }
        python3 scripts/release.py
        cd dist/arch
        makepkg -si
        ;;
    *debian*|*ubuntu*|*linuxmint*)
        python3 scripts/build_deb.py
        echo 'Se instalará Imprimir Fácil y las dependencias desde los repositorios configurados.'
        pkexec /usr/bin/apt-get install "$(pwd)/dist/imprimirfacil_0.1.0-1_all.deb"
        ;;
    *) echo 'Distribución no compatible. Consulta README.md.' >&2; exit 1 ;;
esac
