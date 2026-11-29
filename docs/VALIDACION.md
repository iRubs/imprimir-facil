# Validación de la entrega 0.1.0

Fecha: 19 de noviembre de 2026.

## Entorno y evidencia

- Python 3.14.10, PyGObject/GTK3 disponibles en una sesión gráfica real del entorno.
- pypdf 7.1.1 para la suite principal, ReportLab 5.1.0 y Pillow 13.0.0.
- Ghostscript y Poppler reales, LibreOffice real con bubblewrap sin red.
- **42 pruebas aprobadas**, incluida la prueba GTK optativa.
- **41 pruebas aprobadas** del núcleo/CLI con pypdf **4.0.2**, versión disponible en
  Ubuntu 24.04 (base de Mint 22). La prueba GTK no se repitió en esa variante.
- `ruff check src tests scripts`: aprobado.
- `black --check src tests scripts`: aprobado (35 archivos Python).
- Sintaxis de `src/` analizada con gramática Python 3.10. No equivale a ejecutar la
  suite en un intérprete Python 3.10; ese intérprete no está instalado en el entorno.
- Las advertencias de la suite gráfica corresponden a APIs de asyncio depreciadas
  dentro de PyGObject en Python 3.14; no hubo errores de callbacks de la aplicación.

## Cobertura realizada

Rangos válidos/erróneos, límites, pares/impares, reordenamiento, imposición N-up y
cuadernillo, blanco final de dúplex, secuencia de reversos y bloqueo hasta terminar
primera pasada, rechazo de reversos duplicados, perfiles y tipos inválidos,
retención/borrado de historial, reimpresión y su registro, contraseña/corrupción PDF,
unión/rotación/compresión/imágenes, compatibilidad de opciones IPP y PPD, calidad y
papel combinados ESC/P-R, conflicto entre defaults, solo-negro explícito, identidad
de colas, reparación idempotente con backend controlado, rechazo de colas ajenas y
borrado con trabajos pendientes, rutas con ñ/espacios/metacaracteres y CLI real,
subprocess sin shell/timeout, detección de distro, preservación de acciones Thunar,
catálogo gettext y conversión RTF real a PDF sin acceso a red.

La prueba de grises renderiza un PDF de color convertido con Ghostscript y comprueba
igualdad R=G=B en todos los píxeles. La integración con backend simulado comprueba
además los canales del PDF efectivamente guardado en su spool y las opciones de
impresión enviadas. No solo se comprueba la presencia de una cadena `Gray`.

La prueba GTK abre una ventana, carga un PDF, imprime en simulación, aplica N-up y
marca de agua, actualiza vista, guarda favorito, consulta trabajos y regresa al modo
simple. La captura `modo-simple.png` se dibuja desde los widgets GTK reales después
de esperar su primer frame; no es un mockup ni una fotografía de una impresión física.

## Empaquetado y comprobaciones de distribución

- Wheel Python y sdist construidos con setuptools/build.
- `.deb` generado en formato Debian 2.0, con miembros ar y archivos tar válidos.
  Se inspeccionan dependencias, archivos, permisos y propietario root en el archivo.
- PKGBUILD con checksum SHA-256 real del tarball completo de fuente.
- `.SRCINFO` comparado con `makepkg --printsrcinfo` y fuente verificada con makepkg.
- Lanzador comprobado con `desktop-file-validate`; solo informa la sugerencia de que
  Office y Utility son dos categorías principales, ambas solicitadas para integración.
- Sintaxis de install/uninstall comprobada con `sh -n`, PKGBUILD con `bash -n`.
- Catálogo gettext compilado y leído con `GNUTranslations`.

Estos chequeos no instalan paquetes, no ejecutan apt/pacman con privilegios y no
configuran una impresora física. No se certifica instalación limpia en Mint/Arch,
polkit, integración del panel XFCE ni resultados de ESC/P-R sin esos equipos.
La matriz pendiente de validación está en PRUEBAS_MANUALES.md.

## Corrección de pestañas — 29 de noviembre de 2026

Se reprodujo el problema con un clic nativo X11 sobre el texto de la pestaña:
con una etiqueta seleccionable se quedaba en la página anterior; con la etiqueta
no seleccionable se abrió la página solicitada. Las etiquetas de navegación y
formularios no seleccionan texto por defecto. Los mensajes de estado y nombres de
archivo mantienen la selección explícita para poder copiarlos. La suite completa
con GTK volvió a aprobar sus 42 pruebas después de esta corrección.
