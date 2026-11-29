# Pruebas manuales con Epson EcoTank L3250 real

**Pendientes. No realizadas en el entorno de desarrollo.** Completar por cada
sistema y conexión; guardar diagnóstico y muestras impresas. CUPS completado no
basta para afirmar que salió la hoja ni que solo se consumió tinta negra.

## Registro del entorno

- Fecha, persona y versión de la aplicación:
- Distribución/versión, XFCE, Python, CUPS/cups-filters:
- Conexión USB o Wi-Fi; versión de firmware, sin publicar serial/IP:
- Cola original, modelo/PPD exacto, paquete y versión del controlador:
- ¿Anuncia IPP o IPP-over-USB? Resultado de creación `everywhere`:
- Opciones reales `lpoptions -p COLA -l`, atributos IPP y defaults:
- Idioma/tema, resolución de pantalla y escala de fuentes:

## 1. Instalación y configuración

- [ ] Mint 22.x XFCE limpio: instalar `.deb`, resolver dependencias, abrir sin terminal.
- [ ] Arch XFCE limpio/actualizado: `makepkg -si`, sin ejecutar makepkg como root.
- [ ] Fuente en Python 3.10+ con dependencias; no elevar script modificable.
- [ ] Primer inicio sin CUPS activo: mensaje claro, activar con autenticación polkit.
- [ ] Cancelar autenticación: conservar estado anterior y permitir reintentar.
- [ ] Detectar cola instalada; USB desconectado/conectado; Wi-Fi y mDNS/Avahi.
- [ ] Si driverless falla, usar ESC/P-R L3250 exacto. No usar otro modelo por similitud.
- [ ] Crear colas; verificar mismo `device-uri`, driver y defaults con herramientas CUPS.
- [ ] Reparar dos veces sin duplicar; verificar que otra cola con nombre coincidente no cambie.
- [ ] Forzar fallo parcial de configuración en entorno de prueba; reparar sin borrar trabajos.
- [ ] Eliminar colas sin trabajos; no tocar la física. Con trabajo pendiente, rechazar borrado.
- [ ] Cambiar marca/URI con administrador de pruebas: app rechaza modificar/eliminar esa cola.
- [ ] Imprimir página de prueba, examinar legibilidad y márgenes; confirmar fin del asistente.

## 2. Función decisiva: navegador y B/N

Usar PDF con texto negro, bloques rojo/verde/azul y foto. Mantener idénticos papel y
calidad al comparar. Nunca inferir tinta usada solo a partir del aspecto gris.

- [ ] Firefox: elegir cola B/N sin tocar otro ajuste; hoja en grises.
- [ ] Chrome/Chromium: mismo procedimiento.
- [ ] LibreOffice y visor PDF: mismo procedimiento.
- [ ] Repetir con diálogos que muestran nombres técnicos en lugar de descripciones.
- [ ] Verificar si el navegador sobrescribe el modo de color; documentar el paso necesario.
- [ ] Cola Color mantiene los colores; cola Borrador anuncia y produce menor calidad.
- [ ] Cola Fotos anuncia papel/alta calidad y los mantiene tras reiniciar CUPS.
- [ ] Si no hay opción B/N inequívoca, la app rechaza crear esa cola y explica por qué.
- [ ] Desde la app: comparar PDF original, vista de resultado y hoja impresa.
- [ ] «Solo negro»: únicamente si hay opción explícita; revisar documentación/consumo real.
- [ ] Comparar driverless y ESC/P-R en cada conexión y registrar cuál funciona mejor.

## 3. Flujo simple y accesibilidad

- [ ] Persona sin experiencia completa archivo → B/N/color → imprimir sin ayuda.
- [ ] PDF, JPG, PNG, TXT UTF-8, DOC/DOCX/ODT, XLSX y PPTX con tildes/ñ/espacios.
- [ ] Arrastrar archivo y navegar vista; copiar original intacto; actualizar resultado.
- [ ] Usar solo teclado, Tab/Shift+Tab, Alt+E/B/I; comprobar foco y nombres accesibles.
- [ ] Tema claro/oscuro, fuente grande, escala 100/150/200 % y pantalla 1366×768.
- [ ] Copias 1 y varias; rango `1-3,5`; orientación horizontal.
- [ ] Ocultar modo avanzado desactiva sus ajustes; favorito vuelve a mostrarlos.
- [ ] Progreso y estado comprensibles durante archivo grande, sin ventana congelada.

## 4. Avanzado y PDF

- [ ] Pares/impares, rangos repetidos y orden inverso; inválidos no imprimen nada.
- [ ] Intercalado con dos copias de tres páginas.
- [ ] N-up 2/4/6/9 con borde; orden de lectura correcto.
- [ ] A4, Carta, Oficio, A5, 10×15, 13×18 y DL si anuncia el controlador.
- [ ] Tamaño de foto medido y sin bordes solo donde se anuncie; no cortar texto esencial.
- [ ] Escala real y 50/150 %, margen 0/5/15 mm; entender recortes de tamaño real.
- [ ] Calidad/tipo de papel anunciados; combinación no admitida da explicación.
- [ ] Marca de agua texto/imagen, encabezado/pie y números coinciden con vista.
- [ ] Brillo/contraste solo para imágenes; no aplicarlos silenciosamente a PDF.
- [ ] Unir, reordenar `3,1,2`, omitir página, rotar, comprimir, convertir varias imágenes.
- [ ] Salida protegida contra sobreescritura del original.

## 5. Dúplex manual y cuadernillo

Primera prueba con cuatro hojas/carillas numeradas y flecha «ARRIBA»; marca con lápiz
la cara y extremo antes de cargar para aprender la alimentación. Anota el resultado.

- [ ] Cara de carga y salida real de la L3250:
- [ ] Cómo reinsertar el bloque, qué borde entra y si invertir el orden de reversos:
- [ ] Páginas 1–4 por borde largo, luego borde corto.
- [ ] Documento de cinco páginas: cara 6 en blanco; frente/reverso no se desfasan.
- [ ] CUPS ocupado/retenido: no permitir segunda pasada.
- [ ] Trabajo cancelado/fallido: no continuar; confirmar nueva impresión manualmente.
- [ ] No enviar dos veces los reversos; confirmar físicamente que salieron todas las hojas.
- [ ] Dos copias se rechazan antes de enviar el primer trabajo.
- [ ] Cuadernillo de 5, 8 y 12 páginas: doblar y comprobar secuencia/orientación.
- [ ] Abandonar o cerrar no envía reversos y explica que el primer trabajo sigue en CUPS.

## 6. Estado, errores, historial y escritorio

- [ ] Apagar impresora: no afirmar conexión física a partir de «inactiva» de CUPS.
- [ ] CUPS apagado, papel vacío/atascado, tinta baja y desconexión durante trabajo.
- [ ] Niveles IPP desconocidos: no mostrar porcentajes inventados; comparar con tanques.
- [ ] Cola: retener/liberar/cancelar/prioridad con permisos de usuario normal.
- [ ] Notificaciones al completar/fallar; el texto distingue CUPS de comprobación física.
- [ ] Reimprimir trabajo simple; historial de 20 archivos, contador estimado y borrar todo.
- [ ] Desktop MIME, Thunar con varios archivos y nombre extraño; conservar otras acciones.
- [ ] AppIndicator en panel XFCE con estado y atajos; ausencia no bloquea la app.
- [ ] Archivo corrupto, cifrado, formato desconocido, ruta inexistente y falta de LibreOffice.
- [ ] Diagnóstico revisable sin documentos ni URI; log rota al superar el límite.
- [ ] Dos instancias: rechazo comprensible; cerrar app permite CLI/Thunar.

## 7. Opcionales y desinstalación

- [ ] SANE detecta L3250, modos Color/Gray anunciados y escaneo PDF/JPG correcto.
- [ ] Si SANE no soporta el equipo, Epson Scan 2 exporta PDF que abre la app.
- [ ] Copia rápida requiere revisar/enviar y no imprime una hoja inadvertidamente.
- [ ] Epson Printer Utility abre; comprobar inyectores/limpieza según manual Epson.
- [ ] Alineación: registrar procedimiento real disponible, sin comandos inventados.
- [ ] Desinstalación con/sin colas, sin borrar impresora original ni documentos del usuario.

## Decisión empírica final del controlador

| Sistema/conexión | IPP Everywhere | ESC/P-R y versión | B/N navegador | Fotos | Dúplex manual | Elección |
| --- | --- | --- | --- | --- | --- | --- |
| Mint / USB | Pendiente | Pendiente | Pendiente | Pendiente | Pendiente | Pendiente |
| Mint / Wi-Fi | Pendiente | Pendiente | Pendiente | Pendiente | Pendiente | Pendiente |
| Arch / USB | Pendiente | Pendiente | Pendiente | Pendiente | Pendiente | Pendiente |
| Arch / Wi-Fi | Pendiente | Pendiente | Pendiente | Pendiente | Pendiente | Pendiente |
