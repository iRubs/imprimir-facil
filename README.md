# Imprimir Fácil 0.1.0

Aplicación local y ligera para imprimir desde Linux/XFCE en **tres pasos**:
elegir archivo → elegir Blanco y Negro o Color → IMPRIMIR.
Python 3.10+, GTK3, CUPS y procesamiento PDF local. Nombre configurable.

**Versión inicial para validación. No se ha probado una Epson L3250 física.**
Las pruebas usan un backend simulado que guarda PDFs y opciones, Ghostscript,
Poppler y una sesión GTK real. No confundir esto con certificación del controlador.

![Modo simple en GTK3, tema oscuro, backend simulado](docs/modo-simple.png)

## Qué incluye

- Arrastrar archivos locales, selector, vista previa navegable del original y del
  resultado, copias, páginas, orientación, B/N y color. El modo simple es el inicial.
- CLI, backend pycups y simulador persistente. Sin shell para ejecutar comandos.
- Detección de colas Epson, dispositivos CUPS USB/DNS-SD y controladores instalados;
  asistente para dependencias, CUPS/Avahi, dispositivo, colas y página de prueba.
- Colas **Blanco y Negro**, **Color**, **Borrador B/N** y **Fotos** con valores
  obtenidos del controlador. Las no soportadas se omiten con explicación.
  Los nombres técnicos CUPS son `IF-L3250-<hash del dispositivo>-BN/Color/Borrador/Fotos`;
  la descripción visible incluye «Epson L3250 – Blanco y Negro», etc.
- Rangos, pares/impares, orden inverso, intercalado, 2/4/6/9 páginas por hoja,
  borde, escala, márgenes uniformes, A4/Carta/Oficio/A5/fotos/sobre DL, calidad y papel.
- Dúplex manual en dos pasadas con dibujo, espera del primer trabajo y confirmación
  del papel; borde largo/corto, orden de reversos configurable, cuadernillo con blancos.
- Conversión real del PDF a grises mediante Ghostscript. «Solo negro» y «sin bordes»
  se desactivan si no se detectan opciones explícitas. Los valores no soportados se rechazan.
- Brillo/contraste para imágenes, marca de agua de texto o imagen, número,
  encabezado y pie. Vista de resultado materializado antes de imprimir.
- Herramientas para unir, reordenar/eliminar, rotar, convertir imágenes y comprimir PDFs.
- Perfiles con nombre, favoritos, historial de 20 PDFs preparados, reimpresión,
  estimación de caras enviadas B/N/color, borrar historial.
- Trabajos propios: ver, retener, liberar, cancelar, aumentar prioridad.
- Estado de CUPS y motivos traducidos, tinta IPP si se informa, notificaciones y
  AppIndicator opcionales. Exportación local de diagnóstico.
- Escaneo SANE a PDF/JPG y copia rápida que abre el escaneo para revisarlo e imprimir.
- Lanzador, icono SVG, «Abrir con», acciones Thunar conservando las ajenas,
  `.deb`, PKGBUILD con checksum real, `.SRCINFO` y scripts de instalación/desinstalación.
- gettext preparado, catálogo inicial inglés y español predeterminado (`es_SV`).
  La traducción inglesa es parcial: los textos todavía no traducidos siguen en español.

## Instalar en Linux Mint XFCE

El `.deb` usa los paquetes oficiales de **Mint 22.x / Ubuntu 24.04 o posteriores**.
Ubuntu 24.04 publica `python3-pypdf` 4.0.2; Mint 21.x no incluye ese paquete con
la versión necesaria. En Mint 21 se puede ejecutar el núcleo/interfaz en un venv,
pero el paquete administrativo completo requiere actualizar Mint o preparar una
adaptación de dependencias. No se fuerza la instalación con dependencias rotas.

Desde la carpeta de entrega:

```sh
sudo apt install ./dist/imprimirfacil_0.1.0-1_all.deb
imprimirfacil
```

Alternativa que construye el `.deb` localmente y solicita autorización con polkit:

```sh
./install.sh
```

La instalación necesita repositorios accesibles. El uso normal no descarga nada.
Dependencias principales declaradas: Python, GTK3/PyGObject, pycups, pypdf, Pillow,
ReportLab, CUPS/cups-filters, Ghostscript, Poppler y polkit. LibreOffice/bubblewrap, SANE,
AppIndicator y el controlador Epson son opcionales y se explican en el asistente.

## Instalar en Arch Linux XFCE

No compiles paquetes como root. Instala `base-devel` si hace falta y coloca juntos
los archivos de `dist/arch/`:

```sh
cd dist/arch
makepkg -si
imprimirfacil
```

Desde el árbol fuente también puedes usar `./install.sh`, que genera el tarball y
PKGBUILD en `dist/arch/` antes de llamar a `makepkg -si`. `PKGBUILD.in` es una plantilla;
`PKGBUILD` y `.SRCINFO` entregados llevan el SHA-256 del tarball entregado.

El botón de instalar dependencias en Arch ejecuta `pacman -Syu --needed`:
**incluye actualización del sistema** para evitar actualizaciones parciales, y lo
explica antes de pedir autenticación. No ejecuta ayudantes AUR como root.

## Primera configuración con la L3250

1. Enciende la impresora. Para red, usa la misma Wi-Fi; para USB, conecta el cable.
2. Abre **Configurar**. Instala las herramientas necesarias y activa CUPS/Avahi si
   hace falta. Cada operación administrativa utiliza el helper instalado, con polkit.
3. Pulsa **Detectar USB y red**. Si aparece una cola física L3250, selecciónala.
   Si solo aparece el dispositivo, selecciona un controlador y pulsa **Añadir**.
4. Prueba **IPP Everywhere** solo si el dispositivo anuncia IPP. El propio `lpadmin
   -m everywhere` verifica el servicio al crear la cola; no se supone que todo USB
   o servicio socket admita IPP. `ipp-usb` solo ayuda si ese dispositivo implementa
   IPP-over-USB. Si falla o no anuncia B/N, instala ESC/P-R y vuelve a detectar.
5. Pulsa **Crear colas / Reparar**. La app clona el mismo dispositivo y PPD,
   descubre opciones, fija los predeterminados y comprueba la lectura de vuelta.
6. Selecciona la cola B/N en la ventana principal y usa **Imprimir página de prueba**.
   Revisa la hoja y confirma «La página salió bien». Prueba además un PDF de colores
   desde Firefox y Chrome con la cola B/N.

Epson ofrece **ESC/P-R** para la L3250; no se elige ESC/P-R2 automáticamente por el
nombre de la familia. En Mint, el asistente puede instalar `printer-driver-escpr`;
si el paquete no incluye L3250, utiliza el [centro oficial de Epson](https://download-center.epson.com/softwares/?device_id=L3250+Series&language=es&os=DEBX64&region=ES).
En Arch el paquete habitual es `epson-inkjet-printer-escpr` de AUR: revisa el PKGBUILD
y constrúyelo como usuario. La app no descarga ni ejecuta ese código por su cuenta.
No elimina una cola previa ni sustituye un modelo por otro sin evidencia.

Si CUPS restringe el descubrimiento de dispositivos al administrador y no aparece
ninguno, instala la cola física mediante la herramienta de impresoras de XFCE
(`system-config-printer`) y vuelve a detectarla. Se mantiene el límite de privilegios;
no se concede acceso administrativo permanente para explorar dispositivos.

**B/N no garantiza solo tinta negra.** El PDF generado por la app es gris y el
controlador recibe una opción monocromática anunciada. El firmware puede mezclar
tintas. Las colas del navegador son predeterminados que otra aplicación puede
sobrescribir; no son un filtro que prohíba color. La app verifica la configuración,
pero solo una prueba física permite evaluar la salida del controlador y el consumo.

## Uso diario y avanzado

Abre un archivo, elige B/N o Color y pulsa IMPRIMIR. La vista inicial es del original;
**Ver resultado con ajustes** muestra el PDF transformado. Después de cambiar ajustes,
actualiza la vista. La vista no simula el área no imprimible ni los colores de la tinta.

El modo avanzado conserva sus controles al ocultarlo, pero **no los aplica cuando está
oculto**. Un favorito vuelve a mostrarlo para que puedas revisar lo que se va a usar.
Los tamaños y calidades se validan contra el controlador antes de enviar un trabajo;
no se reemplazan silenciosamente por otros. El margen es igual en los cuatro lados.

Dúplex manual: utiliza primero cuatro páginas numeradas para calibrar la orientación
de la alimentación, la cara imprimible y el orden de los reversos. La L3250 no tiene
dúplex automático. Imprime una copia por ciclo, espera el fin del trabajo y las hojas,
reintroduce el bloque y confirma. No asumas que la app puede detectar cómo colocaste
el papel. «Borde corto» rota el contenido de los reversos 180°. En cuadernillo la app
impone dos páginas por cara en horizontal y completa grupos de cuatro con blancos.
La reimpresión de un trabajo dúplex desde el historial pide usar el asistente otra vez.

Las herramientas PDF guardan otra copia; el orden `3,1,2` conserva exactamente ese
orden y omitir una página la elimina. La compresión `/ebook` puede perder calidad
y no garantiza un archivo menor. Los TIFF de varias páginas usan la primera imagen;
para documentos escaneados de varias hojas, usa un PDF o varios archivos de imagen.

### Desde terminal

```sh
imprimirfacil --listar
imprimirfacil --bn 'Tarea de María.pdf' --copias 2 --paginas 1-3,5 --cola IF-L3250-HASH-BN
imprimirfacil --color foto.jpg --cola Epson-L3250
imprimirfacil --bn tarea.pdf --perfil 'Tareas B/N' --cola Epson-L3250
imprimirfacil --gui documento.pdf
imprimirfacil --thunar-instalar
imprimirfacil --thunar-eliminar
```

`--bn` o `--color` envían el archivo inmediatamente; sin ellos se abre la interfaz.
`--gui` siempre abre una ventana. Usa `--` antes de un nombre que comience con guion.
La CLI y la interfaz comparten un bloqueo de usuario para proteger configuración e
historial: si hay otra instancia abierta, ciérrala antes de usar una acción directa.

### Desde Firefox/Chrome y Thunar

En el diálogo de impresión elige la descripción «Epson L3250 – Blanco y Negro» o el
nombre `IF-L3250-…-BN`. Revisa que el navegador no reemplace el ajuste por «Color».
Los diálogos que muestran solo nombres técnicos usarán el nombre ASCII sin espacios.

En **Impresora y escáner** pulsa «Añadir acciones a Thunar», o usa `--thunar-instalar`.
Se guarda una copia de seguridad de `~/.config/Thunar/uca.xml`; se preservan las otras
acciones. Cierra y vuelve a abrir Thunar. Las acciones usan la cola elegida en la app
y avisan si la CLI no puede imprimir. «Abrir con Imprimir Fácil» no cambia por sí mismo
la aplicación predeterminada de PDF. La bandeja existe mientras la app está abierta
si están disponibles AppIndicator y el plugin de indicadores de XFCE.

## Datos, idioma y privacidad

- Configuración y perfiles: `~/.config/imprimirfacil/`.
- Historial y hasta 20 PDFs completos preparados: `~/.local/state/imprimirfacil/`.
  Contienen el documento, incluidas marcas agregadas; no están cifrados. Puedes
  borrarlos con el botón del historial. Directorios privados y PDFs modo 0600.
- Logs: misma carpeta de estado, rotación de 512 KB × 4 archivos como máximo.
- Registro administrativo de colas: `/var/lib/imprimirfacil/queues.json`, propiedad root.
- Se respetan `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`.
- Sin telemetría, comprobaciones de actualización ni conexiones web automáticas.
  CUPS usa la red local para descubrimiento e impresión cuando corresponde.
- El diagnóstico se guarda localmente en `.tar.gz`. Oculta URI y carpeta personal en
  la salida de CUPS; los nombres de colas y modelos permanecen. Revísalo antes de compartir.
- LibreOffice convierte con macros bloqueadas, perfil separado y bubblewrap sin red,
  con el sistema de archivos de solo lectura salvo la carpeta temporal. Si bubblewrap
  o los espacios de nombres del kernel no están disponibles, no se convierte Office:
  exporta el archivo como PDF. Ghostscript utiliza `-dSAFER`. Mantén actualizadas
  estas herramientas; el aislamiento no sustituye las correcciones de seguridad.

El idioma inicial es español salvadoreño. Con la app cerrada se puede editar
`config.json` y agregar `"language": "en"` o `"app_name": "Mi impresora"`.
El catálogo inglés es inicial; completa `po/en.json` y ejecuta `python3 scripts/i18n.py`.
`po/imprimirfacil.pot` sirve como punto de partida para traducciones adicionales.

## Solución de problemas

| Situación | Qué hacer |
| --- | --- |
| No se puede conectar a CUPS | Configurar → Activar CUPS, o revisar `systemctl status cups` con el administrador. |
| No aparece la L3250 | Encenderla, revisar USB/misma Wi-Fi y Avahi; instalar cola física en la herramienta de impresoras y volver a detectar. |
| No anuncia B/N, calidad o tamaño | Instalar el controlador exacto de L3250; la app no inventa una opción desconocida. |
| B/N sale con tintas de color | Revisar opciones del navegador/controlador; gris del documento no equivale a consumo exclusivo de negro. |
| PPD combina papel y calidad | Se admiten combinaciones conocidas anunciadas; si no se reconoce una, usar Normal u otra combinación compatible en CUPS. |
| Trabajo pendiente y papel sin salir | CUPS puede aceptar trabajo aunque la impresora no responda; encenderla y revisar papel/red. No reenviar varias veces sin revisar Cola. |
| Sin tinta informada | Revisar tanques visualmente; no se inventan porcentajes ni se sondea con comandos propietarios. |
| Archivo con contraseña o dañado | Guardar copia sin contraseña o exportar nuevamente como PDF. |
| Office no convierte | Instalar LibreOffice Writer/Calc/Impress y bubblewrap o exportar PDF desde la aplicación original. |
| Configuración JSON dañada | Con la app cerrada, guardar copia y renombrar el JSON afectado; se regenerará con valores iniciales. |
| Bandeja/avisos no aparecen | Instalar libnotify y AppIndicator, comprobar el panel XFCE. La ventana principal sigue mostrando estado. |
| Escáner no aparece | Instalar SANE; si no es compatible, usar Epson Scan 2 y abrir aquí su PDF. |
| Limpieza o alineación | Usar Epson Printer Utility o el manual del equipo; no se emiten comandos `escputil` no verificados. |

## Desarrollo y pruebas

```sh
python3 -m venv --system-site-packages .venv
. .venv/bin/activate
pip install -e '.[dev]'
ruff check src tests scripts
black --check src tests scripts
pytest -q
# En una sesión gráfica, usando siempre el backend simulado:
IMPRIMIRFACIL_TEST_GTK=1 pytest -q tests/test_ui.py
imprimirfacil --gui --simular /tmp/mi-cola-simulada
imprimirfacil --bn archivo.pdf --simular /tmp/mi-cola-simulada
```

GTK y pycups se instalan mediante la distribución; no vienen dentro del wheel Python.
La instalación `pip -e` sirve para desarrollo; **no instala el helper privilegiado**.
Los cambios administrativos necesitan el `.deb` o paquete Arch instalado en `/usr`.
No ejecutes toda la interfaz como root ni eleves un script de una carpeta modificable.

```sh
python3 scripts/i18n.py
python3 scripts/build_deb.py
python3 scripts/release.py
```

Consulta [ARQUITECTURA](docs/ARQUITECTURA.md), [PRUEBAS_MANUALES](docs/PRUEBAS_MANUALES.md),
[VALIDACION](docs/VALIDACION.md) y [LIMITACIONES](docs/LIMITACIONES.md).

## Desinstalar

Con la app cerrada:

```sh
./uninstall.sh --remove-queues
```

Primero elimina solo las colas registradas que no tienen trabajos pendientes,
retira sus acciones de Thunar y pide al gestor quitar la aplicación. Sin
`--remove-queues` conserva las colas para otras aplicaciones. El gestor no elimina
CUPS, controladores ni documentos personales automáticamente. Para borrar datos
personales, usa primero el botón Borrar historial y después elimina, si quieres,
las carpetas de configuración/estado indicadas arriba. No se modifica la cola física.
El registro root se conserva para reconocer colas que sigan instaladas.

## Licencia y fuentes

MIT para el código propio: permite adaptar y redistribuir la herramienta en equipos
familiares y distribuciones con pocas restricciones. No se redistribuyen aquí los
drivers Epson; las dependencias conservan sus propias licencias.

Fuentes primarias consultadas el 19 de noviembre de 2026:

- [Epson L3250: descargas Linux](https://download-center.epson.com/softwares/?device_id=L3250+Series&language=es&os=DEBX64&region=ES).
- [Manual ESC/P-R](https://download.ebz.epson.net/man/linux/escpr.html).
- [Epson Printer Utility](https://download.ebz.epson.net/man/linux/utility.html).
- [Manual de la L3250](https://download4.epson.biz/sec_pubs/l3250_series/useg/en/manual.pdf).
- [Administración CUPS](https://www.cups.org/doc/admin.html) y [lpadmin](https://www.cups.org/doc/man-lpadmin.html).
- [Opciones de impresión CUPS](https://www.cups.org/doc/options.html).
- [API pycups](https://github.com/OpenPrinting/pycups/blob/master/cupsconnection.c).
- [pypdf en Ubuntu 24.04](https://packages.ubuntu.com/noble/python3-pypdf).
