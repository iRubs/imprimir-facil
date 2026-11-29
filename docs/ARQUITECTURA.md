# Arquitectura y decisiones

## Capas

`src/imprimirfacil/core/` no importa GTK. `models` valida ajustes y perfiles;
`pages` implementa selecciones y planes de imposición; `documents` convierte,
maqueta y produce PDFs finales; `capabilities` interpreta opciones; `backend`
aísla CUPS y simulación; `service` coordina impresión e historial; `storage`
escribe JSON atómicamente; `extras` reúne diagnóstico y escaneo; `desktop` integra
Thunar. `setup`, `queues` y `admin` forman el límite administrativo.

`cli/main.py` selecciona impresión directa o GTK. `ui/` contiene widgets,
ventana, controles avanzados y asistente. Un ejecutor con un trabajador serializa
las conversiones y llamadas de impresión. Los callbacks de interfaz vuelven al
hilo GTK con `GLib.idle_add`. La ventana muestra progreso y bloquea nuevos envíos
mientras se procesa una operación. CUPS se consulta periódicamente sin bloquear
la interfaz; cerrar espera tareas pendientes. Un bloqueo `flock` impide dos
escritores de la misma cuenta desde CLI y GTK.

## Canalización de impresión

1. Validar ajustes y capacidades del destino, sin enviar páginas.
2. Convertir el archivo a PDF. Imágenes con Pillow/ReportLab; texto UTF-8 con
   ReportLab; Office con LibreOffice headless, perfil temporal exclusivo y bubblewrap
   sin red, con raíz de solo lectura y directorio de trabajo escribible. No se permite
   conversión Office si no puede establecerse ese aislamiento.
3. Seleccionar páginas del documento antes de N-up; evita la ambigüedad de rangos
   sobre páginas de salida que documenta CUPS.
4. Normalizar rotaciones, agregar marcas/texto y materializar escala, márgenes,
   orientación y N-up con pypdf. La página física ya tiene el tamaño final.
5. En cuadernillo, imponer [última, primera], [segunda, penúltima] y completar
   grupos de cuatro. En dúplex normal agregar la última cara vacía si es necesario.
6. Si es B/N, Ghostscript convierte a DeviceGray; la conversión ocurre después de
   marcas e imágenes para que ninguna conserve color en el resultado.
7. Enviar PDF preparado con opciones anunciadas de color/papel/calidad, copias,
   intercalado, una cara, `number-up=1`, sin volver a escalar.

Se conservan PDF preparados, no rutas de archivos originales, para reimpresión
local. Retención de 20 documentos. El contador estima caras enviadas; no mide tinta,
hojas efectivamente consumidas ni terminación física. El borrado quita PDF y metadata.

En dúplex, la primera pasada contiene las caras 1,3,5 del PDF impuesto y la segunda
las 6,4,2 por defecto, incluidos blancos. La inversión depende de la bandeja real y
es configurable. El contenido de la segunda pasada gira 180° al elegir borde corto.
Se permiten una copia y una segunda pasada por sesión, con estado de trabajo CUPS
`completed` y confirmación humana del bloque. Un fallo/cancelación de la primera
pasada no permite continuar. Al salir se abandona el estado temporal; las páginas
ya enviadas siguen en CUPS. No se pretende detectar la orientación física del papel.

## Opciones dinámicas y controladores

La L3250 publica lenguaje ESC/P-R y Epson ofrece el controlador **ESC/P-R** para
Linux. No hay evidencia experimental disponible aquí para afirmar que driverless
funcione mejor en esa unidad. La política es **probar IPP Everywhere solo sobre
servicio IPP anunciado**; CUPS consulta el dispositivo cuando crea la cola. Si
falla, faltan capacidades o solo se anuncia USB/socket, se usa el modelo ESC/P-R
L3250 instalado en CUPS. No se deduce compatibilidad ESC/P-R2 por ser un Epson.
La elección definitiva se documentará con la matriz de pruebas físicas.

Fuentes de opciones: `lpoptions -p COLA -l` para el PPD y atributos IPP
`*-supported` / `*-default` obtenidos por pycups. Se usan coincidencias semánticas
conocidas para reconocer color/calidad/papel, pero los **nombres y valores enviados
se extraen del controlador**, incluidos sus mayúsculas/minúsculas originales.
Se cubren `print-color-mode`, `ColorModel`, `ColorMode`, `Ink`, `InkType`, opciones
de calidad y `MediaType` combinadas comunes de ESC/P-R. Si están presentes IPP y
PPD para color, se fijan ambos para evitar predeterminados contradictorios.
Opciones desconocidas o combinaciones ambiguas se rechazan con explicación.
No es un intérprete universal de todos los PPD; admite extensiones con fixtures.

La app no depende de pikepdf ni img2pdf porque pypdf y Pillow/ReportLab cubren las
operaciones requeridas y reducen dependencias. Resolución directa y combinaciones
no reconocidas se dejan a la configuración CUPS, en lugar de inventar valores.

## Colas y privilegios

Los nombres CUPS no contienen espacios; `-D` establece las descripciones legibles.
Un hash del URI evita mezclar dispositivos. Las cuatro colas clonan dispositivo y
PPD de una cola física L3250. Si no se puede recuperar PPD, solo se permite
`-m everywhere` para un URI ipp/ipps. Las colas no se comparten en red.

La app nunca se ejecuta como root. `pkexec` solo inicia
`/usr/lib/imprimirfacil/admin-helper`, instalado root, con Python aislado (`-I`) y
ruta de módulos fija root. No acepta rutas de PPD, código ni comandos arbitrarios
del usuario. Admite únicamente: instalar un grupo de paquetes de lista fija,
activar CUPS/Avahi, agregar un dispositivo/modelo revalidado, crear/reparar colas
de un origen validado y eliminar colas registradas. Descarga de paquetes solo por
acción explícita, informando antes de red/actualización Arch.

El helper vuelve a consultar dispositivos, modelos y opciones como administrador;
no confía en un plan de comandos procedente de un JSON de usuario. `lpadmin` y
herramientas se invocan por argumentos con PATH de sistema, sin shell. Un registro
root, token en `printer-location` y URI coincidente son obligatorios para modificar
una cola existente o eliminarla. Se rechazan colisiones. Cada paso creado se registra
antes de aplicar defaults, permitiendo Reparar después de un fallo parcial. No hay
rollback destructivo automático. Eliminar primero comprueba trabajos de todos los
usuarios y se niega si encuentra alguno. La cola física no pertenece a esta operación.

Existe una carrera administrativa si otra herramienta cambia la cola o encola un
trabajo entre la comprobación y `lpadmin -x`; CUPS no proporciona aquí una transacción
multicola. Evita administrar las mismas colas simultáneamente y realiza la limpieza
cuando no estén en uso. El bloqueo del helper serializa operaciones propias.

## Mantenimiento y escaneo

No se enviaron comandos `escputil` ni secuencias ESC/P propietarias: no existe en
esta entrega evidencia de que sean apropiados para L3250. La UI abre
`epson-printer-utility` si está instalado; su manual documenta niveles, inyectores
y limpieza, con compatibilidad por verificar. La alineación queda en el manual o
la utilidad Epson. La página de prueba de la app es tipográfica, no un patrón de
inyectores. Los niveles IPP negativos/desconocidos se ocultan, y se solicita revisar
tanques. El firmware puede no publicar niveles o calcularlos de manera aproximada.

SANE es un módulo independiente. Se detectan dispositivos y modos anunciados,
se escanea una hoja en PNG y se guarda PDF/JPG. No se fuerza una resolución no
anunciada. Copia rápida abre el archivo para que la persona confirme color y copias.
No hay protocolo de control automático de Epson Scan 2; se indica usar su aplicación
si SANE no detecta el equipo.

## Distribución, privacidad y licencia

El `.deb` y el paquete Arch instalan el mismo árbol `/usr/lib/imprimirfacil`,
lanzadores `/usr/bin`, icono, desktop y política polkit. El wheel es para desarrollo,
sin helper ni integración del sistema. El constructor `.deb` usa formato Debian 2.0
con ar/tar para poder ejecutarse también en Arch sin dpkg; se comprueba su extracción.
El tarball fuente excluye los PKGBUILD generados para evitar checksums circulares.

MIT se aplica al código propio. CUPS, pycups, GTK y herramientas se instalan como
paquetes externos con sus licencias. No se incluye ni se redistribuye software Epson.
No hay telemetría. Los informes no contienen documentos, pero sí nombres de colas;
los temporales se eliminan al cerrar y el historial retiene explícitamente 20 PDFs.

Referencias primarias y versiones de distribución: consultar enlaces del README.
