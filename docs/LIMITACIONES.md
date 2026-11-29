# Alcance verificable y limitaciones de 0.1.0

Esta entrega contiene implementación, simulador, pruebas y paquetes construidos.
No se conectó una Epson L3250 ni se instaló la app sobre una Mint/XFCE o Arch/XFCE
limpia. Hay una prueba gráfica real GTK sobre el entorno disponible.

## Hardware y controladores pendientes

- No se puede elegir empíricamente un ganador driverless/ESC/P-R sin probar la unidad.
  Epson publica ESC/P-R para L3250; IPP solo se intenta sobre servicios que lo anuncien.
- Confirmar defaults de colas no demuestra que todos los navegadores/controladores los
  respeten. El navegador puede sobrescribirlos. No hay filtro universal que fuerce
  monocromo en las colas; el PDF que pasa por la app sí se convierte a gris.
- Un PDF gris y modo monocromo no garantizan consumo exclusivo de negro. Solo-negro
  se ofrece únicamente si existe una opción explícita, todavía sin certificar tinta real.
- Borrador/fotos/sin-bordes dependen de opciones reconocibles anunciadas. Las colas no
  soportadas se omiten con explicación; no se cambia el nombre a una configuración falsa.
- No se usa SNMP propio para estimar tinta; se muestran atributos IPP si CUPS los ofrece.
- Orden de papel y giro de dúplex se calibran en la impresora; el dibujo es general,
  no una afirmación del recorrido exacto de una unidad no examinada.
- Limpieza, patrón de inyectores y alineación no están implementados como comandos
  directos: no se verificó un protocolo seguro para L3250. Se abre la utilidad Epson
  instalada para funciones que su manual documenta; alineación queda en su manual.
- SANE es optativo y por probar. No se implementa el protocolo propietario de Epson
  Scan 2. No hay alimentador automático ni escaneo continuo de varias hojas.

## Alcance de software

- `.deb` completo dirigido a Mint 22.x/Ubuntu 24.04+. Mint 21 requiere adaptar la
  disponibilidad de pypdf; el núcleo funciona con Python 3.10+ y dependencias adecuadas.
- Español por defecto, infraestructura gettext y catálogo inglés inicial, no traducción
  completa. Algunas cadenas dinámicas requieren ampliar la extracción/traducción.
- Márgenes uniformes, sobre DL, brillo/contraste de imágenes, primera imagen por TIFF;
  no todos los posibles controles de un driver profesional se exponen.
- Calidades se seleccionan por semántica conocida, no se configura DPI arbitrario.
  Un controlador con nombres no reconocibles necesita un mapeo adicional y fixture.
- Reordenar trabajos significa aumentar prioridad para trabajos pendientes. No se
  promete una permutación absoluta de toda la cola ni interrupción de páginas en curso.
- Historial: 20 PDFs locales sin cifrar, sin nombres originales, totales estimados de
  envíos recientes. Cerrar/reabrir no restaura una segunda pasada pendiente. La
  reimpresión de dúplex usa el asistente nuevamente.
- Una instancia por usuario. Las acciones de impresión directa piden cerrar otra
  instancia si está abierta; no hay canal IPC para enviarle archivos.
- La bandeja funciona mientras está abierta la app y el panel admite AppIndicator;
  no se instala un servicio residente ni un inicio automático.
- Arch usa el gestor para resolver dependencias y actualizaciones cuando el usuario
  lo solicita. No se construye ni instala AUR automáticamente.
- No se hicieron instalaciones/desinstalaciones reales ni pruebas de polkit en una
  distro destino. El `.deb` se valida como archivo y se extrae; el PKGBUILD se comprueba
  en metadata y checksum, no se presenta como paquete Arch instalado.
- Office depende de LibreOffice y bubblewrap del sistema, y de espacios de nombres
  habilitados en el kernel. Si no se puede aislar la red, se requiere exportar PDF.

La matriz de validación física está en PRUEBAS_MANUALES.md; estas limitaciones no se
ocultan ni se sustituyen por resultados de simulación.
