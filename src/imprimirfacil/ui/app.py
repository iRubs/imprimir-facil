from __future__ import annotations

import gettext
import logging
import os
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

from imprimirfacil.core import desktop, documents, extras  # noqa: E402
from imprimirfacil.core.backend import (  # noqa: E402
    CupsBackend,
    SimulatedBackend,
    ink_status,
    printer_status,
)
from imprimirfacil.core.errors import UserError, friendly_error  # noqa: E402
from imprimirfacil.core.models import PrintSettings  # noqa: E402
from imprimirfacil.core.pages import reorder_range  # noqa: E402
from imprimirfacil.core.service import PendingDuplex, PrintService  # noqa: E402
from imprimirfacil.core.storage import Store  # noqa: E402

from .advanced import Advanced  # noqa: E402
from .widgets import (
    Form,
    button,
    check,
    combo,
    entry,
    label,
    scroll,
    spin,
)  # noqa: E402
from .wizard import Wizard  # noqa: E402

_ = gettext.gettext
LOG = logging.getLogger("imprimirfacil")


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, store: Store, simulation: Path | None = None):
        super().__init__(
            application=app, title=store.settings().get("app_name", "Imprimir Fácil")
        )
        self.store = store
        self.simulation = simulation
        self.backend = None
        self.service = None
        self.source = None
        self.pdf = None
        self.page = 1
        self.count = 0
        self.pending: PendingDuplex | None = None
        self.wizard = None
        self.tray = None
        self.busy = False
        self.closed = False
        self.polling = False
        self.cap_queue = None
        self.tracked = set()
        self.pool = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="imprimirfacil"
        )
        self.temporary = tempfile.TemporaryDirectory(prefix="imprimirfacil-gui-")
        self.work = Path(self.temporary.name)
        self.set_default_size(1040, 740)
        self.set_icon_name("imprimirfacil")
        self.connect("delete-event", self.close_window)
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=16)
        self.add(self.root)
        top = Gtk.Box(spacing=10)
        title = label("Imprimir Fácil")
        title.get_style_context().add_class("title")
        top.pack_start(title, True, True, 0)
        top.pack_start(button("¿Necesitas _ayuda?", self.help), False, False, 0)
        top.pack_start(button("_Configurar", self.configure), False, False, 0)
        self.root.pack_start(top, False, False, 0)
        self.progress = Gtk.Box(spacing=10)
        self.spinner = Gtk.Spinner()
        self.message = label("Elige un archivo para comenzar.", selectable=True)
        self.progress.pack_start(self.spinner, False, False, 0)
        self.progress.pack_start(self.message, True, True, 0)
        self.root.pack_start(self.progress, False, False, 0)
        self.notebook = Gtk.Notebook()
        self.notebook.set_scrollable(True)
        self.root.pack_start(self.notebook, True, True, 0)
        self.simple = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=6)
        self.notebook.append_page(self.simple, label("Imprimir"))
        self.file_button = button(
            "1 · _Elegir archivo o arrástralo aquí", self.choose_file, "large"
        )
        self.simple.pack_start(self.file_button, False, False, 0)
        self.file_name = label(
            "PDF · Imágenes · Word · Excel · PowerPoint · Texto", selectable=True
        )
        self.simple.pack_start(self.file_name, False, False, 0)
        middle = Gtk.Box(spacing=24)
        self.simple.pack_start(middle, True, True, 0)
        preview_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        middle.pack_start(preview_box, True, True, 0)
        self.image = Gtk.Image.new_from_icon_name(
            "document-print-preview", Gtk.IconSize.DIALOG
        )
        self.image.set_size_request(300, 240)
        preview_box.pack_start(scroll(self.image), True, True, 0)
        nav = Gtk.Box(spacing=8)
        nav.pack_start(
            button("← _Anterior", lambda _widget: self.navigate(-1)), False, False, 0
        )
        self.page_label = label("Sin documento")
        nav.pack_start(self.page_label, True, True, 0)
        nav.pack_start(
            button("_Siguiente →", lambda _widget: self.navigate(1)), False, False, 0
        )
        preview_box.pack_start(nav, False, False, 0)
        preview_box.pack_start(
            button("Ver _resultado con ajustes", self.result_preview), False, False, 0
        )
        controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        controls.set_size_request(310, -1)
        middle.pack_start(controls, False, False, 0)
        controls.pack_start(label("2 · Elige cómo imprimir"), False, False, 0)
        self.bn = Gtk.RadioButton.new_with_mnemonic_from_widget(
            None, _("_Blanco y Negro")
        )
        self.color = Gtk.RadioButton.new_with_mnemonic_from_widget(self.bn, _("_Color"))
        for widget in (self.bn, self.color):
            widget.get_style_context().add_class("large")
            controls.pack_start(widget, False, False, 0)
        self.bn.set_tooltip_text(
            _(
                "Convierte el documento a escala de grises y selecciona B/N en el controlador."
            )
        )
        form = Form()
        form.set_margin_start(0)
        form.set_margin_end(0)
        self.copies = form.add_field("_Copias", spin(1, 1, 999))
        self.ranges = form.add_field(
            "_Páginas", entry(placeholder="Todas, o por ejemplo 1-3,5")
        )
        self.orientation = form.add_field(
            "_Orientación",
            combo([("portrait", "Vertical"), ("landscape", "Horizontal")], "portrait"),
        )
        self.queues = form.add_field("_Impresora", combo([], ""))
        self.queues.connect("changed", self.queue_changed)
        controls.pack_start(form, False, False, 0)
        self.print_button = button("3 · _IMPRIMIR", self.print_clicked, "print")
        controls.pack_start(self.print_button, False, False, 0)
        self.quick = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        controls.pack_start(self.quick, False, False, 0)
        self.advanced = Advanced()
        self.notebook.append_page(self.advanced.widget, label("Opciones avanzadas"))
        self.build_tools()
        self.build_profiles()
        self.build_jobs()
        self.build_device()
        self.advanced_toggle = check("_Modo avanzado: mostrar más herramientas")
        self.advanced_toggle.connect("toggled", self.toggle_advanced)
        self.root.pack_start(self.advanced_toggle, False, False, 0)
        self.status = label("Buscando impresora…", selectable=True)
        self.ink = label(
            "Tinta: esperando información del controlador.", selectable=True
        )
        self.root.pack_start(self.status, False, False, 0)
        self.root.pack_start(self.ink, False, False, 0)
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()
        self.connect("drag-data-received", self.dropped)
        css = Gtk.CssProvider()
        css.load_from_data(
            b".large { padding: 10px; font-size: 18px; } .title { font-size: 26px; font-weight: bold; } .print { background-image: none; background-color: #237341; color: white; padding: 14px; font-size: 21px; font-weight: bold; }"
        )
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.show_all()
        self.toggle_advanced(self.advanced_toggle)
        self.refresh_profiles()
        self.refresh_printers()
        self.timer = GLib.timeout_add_seconds(5, self.poll_status)
        self.setup_tray()
        if not simulation and not store.settings().get("setup_done"):
            GLib.idle_add(self.configure)

    def task(self, function, done=None):
        if self.busy or self.closed:
            if not self.closed:
                self.message.set_text(_("Espera a que termine la operación actual."))
            return
        self.busy = True
        self.root.set_sensitive(False)
        self.spinner.start()
        self.message.set_text(_("Procesando…"))
        future = self.pool.submit(function)

        def completed():
            if self.closed:
                return False
            self.busy = False
            self.root.set_sensitive(True)
            self.spinner.stop()
            try:
                result = future.result()
                self.message.set_text(_("Listo."))
                if done:
                    done(result)
            except Exception as exc:
                self.error(exc)
            return False

        future.add_done_callback(lambda _widget: GLib.idle_add(completed))

    def error(self, exc):
        LOG.error("Operación fallida: %s", type(exc).__name__)
        self.message.set_text(friendly_error(exc))
        self.notify(_("No se pudo terminar"), friendly_error(exc))

    def confirm(self, text):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text=text,
        )
        result = dialog.run() == Gtk.ResponseType.OK
        dialog.destroy()
        return result

    def help(self, _widget=None):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.CLOSE,
            text=_("Imprime en tres pasos"),
        )
        dialog.format_secondary_text(
            _(
                "1. Elige tu archivo o arrástralo a la ventana.\n2. Elige Blanco y Negro o Color.\n3. Presiona IMPRIMIR.\n\nSi no aparece tu impresora, pulsa Configurar.\nLas opciones adicionales están en Modo avanzado.\nAtajos: Alt + E (archivo), Alt + B (B/N), Alt + I (imprimir).\n\nEl historial conserva hasta 20 documentos para reimprimir. Puedes borrarlos en Perfiles e historial."
            )
        )
        dialog.run()
        dialog.destroy()

    def configure(self, _widget=None):
        if not self.wizard:
            self.wizard = Wizard(self)
        self.wizard.present()
        return False

    def refresh_printers(self):
        def load():
            backend = (
                SimulatedBackend(self.simulation) if self.simulation else CupsBackend()
            )
            return backend, backend.printers()

        def done(data):
            self.backend, printers = data
            self.service = PrintService(self.backend, self.store)
            previous = self.queues.get_active_id() or self.store.settings().get("queue")
            self.queues.remove_all()
            for name, attrs in printers.items():
                self.queues.append(name, attrs.get("printer-info", name))
            if previous in printers:
                self.queues.set_active_id(previous)
            else:
                self.queues.set_active(0)
            selected = self.queues.get_active_id()
            if selected:
                self.task(
                    lambda: self.backend.capabilities(selected), self.apply_capabilities
                )
            self.status.set_text(
                _("SIMULACIÓN · no imprime en papel")
                if self.simulation
                else _("Selecciona tu impresora.")
            )

        self.task(load, done)

    def apply_capabilities(self, caps):
        self.cap_queue = self.queues.get_active_id()
        for key, title in [("black_only", "Solo negro"), ("borderless", "Sin bordes")]:
            widget = self.advanced.controls[key]
            try:
                if key == "black_only":
                    caps.color(False, True)
                else:
                    if not any(
                        "borderless" in value.lower()
                        for choices in caps.choices.values()
                        for value in choices
                    ):
                        raise UserError("No anunciado")
                widget.set_sensitive(True)
            except UserError:
                widget.set_active(False)
                widget.set_sensitive(False)
                widget.set_tooltip_text(
                    title + ": el controlador no anuncia esta función."
                )

    def queue_changed(self, _widget):
        name = self.queues.get_active_id()
        if name:
            self.store.update(queue=name)

            def refresh_caps():
                if (
                    not self.closed
                    and not self.busy
                    and self.cap_queue != name
                    and self.queues.get_active_id() == name
                ):
                    self.task(
                        lambda: self.backend.capabilities(name), self.apply_capabilities
                    )
                return False

            GLib.timeout_add(300, refresh_caps)

    def choose_path(self, title, save=False, multiple=False):
        dialog = Gtk.FileChooserDialog(
            title=_(title),
            transient_for=self,
            action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(
            _("Cancelar"),
            Gtk.ResponseType.CANCEL,
            _("Guardar") if save else _("Abrir"),
            Gtk.ResponseType.OK,
        )
        if save:
            dialog.set_do_overwrite_confirmation(True)
        else:
            dialog.set_select_multiple(multiple)
        result = None
        if dialog.run() == Gtk.ResponseType.OK:
            result = (
                [Path(p) for p in dialog.get_filenames()]
                if multiple
                else Path(dialog.get_filename())
            )
        dialog.destroy()
        return result

    def choose_file(self, _widget=None):
        path = self.choose_path("Elegir archivo")
        if path:
            self.open_file(path)

    def dropped(self, widget, context, x, y, data, info, time):
        uris = data.get_uris() or []
        paths = [
            Path(unquote(urlparse(uri).path))
            for uri in uris
            if urlparse(uri).scheme == "file"
            and urlparse(uri).netloc in ("", "localhost")
        ]
        if paths:
            self.open_file(paths[0])
            if len(paths) > 1:
                self.message.set_text(
                    _(
                        "Se abrió el primer archivo. Para unir varios, usa Herramientas PDF."
                    )
                )
        Gtk.drag_finish(context, bool(paths), False, time)

    def open_file(self, path: Path):
        folder = Path(tempfile.mkdtemp(dir=self.work, prefix="document-"))

        def load():
            pdf = documents.to_pdf(path, folder)
            return pdf, len(documents.reader(pdf).pages), documents.preview(pdf, folder)

        def done(data):
            self.source = path
            self.pdf, self.count, image_path = data
            self.page = 1
            self.file_name.set_text(path.name)
            self.show_preview(image_path)
            self.message.set_text(
                _("Vista del original. Pulsa Ver resultado para revisar los ajustes.")
            )

        self.task(load, done)

    def show_preview(self, path):
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 500, 390, True)
        self.image.set_from_pixbuf(pixbuf)
        self.page_label.set_text(
            _("Página {page} de {count}").format(page=self.page, count=self.count)
        )

    def navigate(self, step):
        if self.pdf and 1 <= self.page + step <= self.count:
            page, pdf = self.page + step, self.pdf

            def done(path):
                self.page = page
                self.show_preview(path)

            self.task(lambda: documents.preview(pdf, self.work, page), done)

    def settings(self):
        settings = PrintSettings(
            color=self.color.get_active(),
            copies=self.copies.get_value_as_int(),
            pages=self.ranges.get_text(),
            orientation=self.orientation.get_active_id(),
        )
        # Controles avanzados se preservan al ocultarlos; evita imprimir con ajustes ocultos.
        if self.advanced_toggle.get_active():
            settings = self.advanced.read(settings)
        settings.validate()
        return settings

    def result_preview(self, _widget=None):
        if not self.source:
            self.error(UserError("Elige primero un archivo."))
            return
        try:
            settings = self.settings()
        except Exception as exc:
            self.error(exc)
            return
        folder = Path(tempfile.mkdtemp(dir=self.work, prefix="result-"))
        source = self.source

        def load():
            pdf = documents.prepare(source, folder, settings)
            return pdf, len(documents.reader(pdf).pages), documents.preview(pdf, folder)

        def done(data):
            self.pdf, self.count, image_path = data
            self.page = 1
            self.show_preview(image_path)
            self.message.set_text(
                _(
                    "Resultado con los ajustes actuales. Si los cambias, actualiza esta vista."
                )
            )

        self.task(load, done)

    def print_clicked(self, _widget=None):
        try:
            if not self.source or not self.service:
                raise UserError(
                    "Elige un archivo y configura una impresora antes de imprimir."
                )
            if self.pending:
                raise UserError(
                    "Termina o abandona el asistente de doble cara antes de enviar otro documento."
                )
            queue = self.queues.get_active_id()
            if not queue:
                raise UserError("Selecciona tu impresora.")
            settings = self.settings()
            source = self.source
            folder = Path(tempfile.mkdtemp(dir=self.work, prefix="print-"))
            self.task(
                lambda: self.service.print_document(source, queue, settings, folder),
                self.print_done,
            )
        except Exception as exc:
            self.error(exc)

    def print_done(self, result):
        if isinstance(result, PendingDuplex):
            self.pending = result
            self.tracked.add(result.front_job)
            self.duplex_dialog()
        else:
            self.tracked.add(result)
            self.message.set_text(
                _("Trabajo {job} enviado. Puedes seguir su estado en la cola.").format(
                    job=result
                )
            )
            self.refresh_history()

    def duplex_dialog(self):
        dialog = Gtk.Dialog(
            title=_("Doble cara · segunda pasada"), transient_for=self, modal=True
        )
        dialog.set_default_size(580, 400)
        box = dialog.get_content_area()
        box.set_spacing(12)
        box.set_margin_start(20)
        box.set_margin_end(20)
        box.pack_start(
            label(
                "① Imprime las caras delanteras.\n② Espera a que CUPS termine el trabajo y a que salgan TODAS las hojas.\n③ Recoge el bloque sin cambiar el orden y reintrodúcelo con la cara vacía hacia la posición de impresión."
            ),
            False,
            False,
            0,
        )
        drawing = Gtk.DrawingArea()
        drawing.set_size_request(400, 110)

        def draw(widget, cr):
            for x, text in [(40, "1 →"), (250, "← 2")]:
                cr.set_source_rgb(0.2, 0.45, 0.7)
                cr.rectangle(x, 10, 75, 85)
                cr.stroke()
                cr.move_to(x + 12, 56)
                cr.show_text(text)
            cr.move_to(145, 56)
            cr.show_text("↻")

        drawing.connect("draw", draw)
        box.pack_start(drawing, False, False, 0)
        box.pack_start(
            label(
                "El giro depende de cómo recoge el papel tu impresora. Calibra primero con cuatro páginas marcadas. Borde corto gira el contenido de los reversos 180°. La app no conoce la posición física de tus hojas."
            ),
            False,
            False,
            0,
        )
        ready = check("Recogí todas las hojas y las coloqué para imprimir el reverso")
        box.pack_start(ready, False, False, 0)
        feedback = label(
            "Puedes esperar aquí. El botón comprobará que terminó la primera pasada."
        )
        box.pack_start(feedback, False, False, 0)
        send = button("Imprimir reversos", lambda _widget: finish())
        box.pack_start(send, False, False, 0)
        dialog.add_button("Abandonar segunda pasada", Gtk.ResponseType.CANCEL)

        def finish():
            pending = self.pending
            confirmed = ready.get_active()

            def done(job):
                self.pending = None
                dialog.destroy()
                self.print_done(job)

            self.task(lambda: self.service.finish_duplex(pending, confirmed), done)

        def response(widget, result):
            if self.busy:
                return
            if self.confirm(
                "Se abandonará la segunda pasada. La primera pasada enviada seguirá en CUPS; puedes cancelarla desde Cola."
            ):
                self.pending = None
                dialog.destroy()

        dialog.connect("response", response)
        dialog.connect("delete-event", lambda *_: (response(dialog, 0), True)[1])
        dialog.show_all()

    def toggle_advanced(self, widget):
        active = widget.get_active()
        if not active:
            self.notebook.set_current_page(0)
        for i in range(1, self.notebook.get_n_pages()):
            self.notebook.get_nth_page(i).set_visible(active)
        self.notebook.set_show_tabs(active)

    def build_tools(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=20)
        self.notebook.append_page(scroll(box), label("Herramientas PDF"))
        box.pack_start(
            label(
                "Estas herramientas guardan una copia nueva. Usa PDF para unir, rotar o reordenar."
            ),
            False,
            False,
            0,
        )
        self.new_order = entry(
            placeholder="Nuevo orden: 3,1,2 (omitir una página la elimina)"
        )
        box.pack_start(self.new_order, False, False, 0)
        for key, text in [
            ("merge", "Unir varios PDF"),
            ("reorder", "Reordenar / eliminar páginas"),
            ("rotate", "Rotar 90°"),
            ("compress", "Comprimir (puede reducir calidad)"),
            ("images", "Convertir imágenes a PDF"),
        ]:
            box.pack_start(
                button(text, lambda _widget, k=key: self.pdf_tool(k)), False, False, 0
            )

    def pdf_tool(self, kind):
        try:
            sources = (
                self.choose_path("Elegir archivos", multiple=True)
                if kind in ("merge", "images")
                else [self.source]
            )
            if not sources or not sources[0]:
                raise UserError("Elige primero un archivo PDF.")
            order = self.new_order.get_text()
            target = self.choose_path("Guardar copia PDF", save=True)
            if target is None:
                return
            target = target.with_suffix(".pdf")
            # No se reescribe un original abierto accidentalmente.
            if any(target.resolve() == source.resolve() for source in sources):
                raise UserError("Elige otro nombre para conservar el archivo original.")

            def work():
                temporary = Path(tempfile.mkdtemp(dir=self.work)) / "tool.pdf"
                if kind == "merge":
                    documents.merge(sources, temporary)
                elif kind == "images":
                    documents.image_pdf(sources, temporary)
                elif kind == "reorder":
                    documents.select_pages(
                        sources[0],
                        temporary,
                        reorder_range(order, len(documents.reader(sources[0]).pages)),
                    )
                elif kind == "rotate":
                    documents.rotate(sources[0], temporary)
                else:
                    documents.compress(sources[0], temporary)
                shutil.copyfile(temporary, target)
                return target

            self.task(work, self.open_file)
        except Exception as exc:
            self.error(exc)

    def build_profiles(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=20)
        self.notebook.append_page(scroll(box), label("Perfiles e historial"))
        self.profile_name = entry(placeholder="Nombre del perfil")
        self.favorite = check("Mostrar como botón favorito")
        self.profiles = combo([], "")
        for widget in (
            self.profile_name,
            self.favorite,
            button("Guardar ajustes actuales", self.save_profile),
            self.profiles,
            button(
                "Usar perfil",
                lambda _widget: self.load_profile(self.profiles.get_active_id()),
            ),
        ):
            box.pack_start(widget, False, False, 0)
        box.pack_start(
            label(
                "Se conservan hasta 20 PDF preparados en tu equipo para reimprimir. El total es una estimación de caras enviadas, no de consumo de tinta ni de trabajos físicamente completados."
            ),
            False,
            False,
            0,
        )
        self.history_list = Gtk.ListBox()
        box.pack_start(self.history_list, False, False, 0)
        self.totals = label("")
        box.pack_start(self.totals, False, False, 0)
        box.pack_start(
            button("Borrar historial y documentos guardados…", self.clear_history),
            False,
            False,
            0,
        )
        self.refresh_history()

    def save_profile(self, _widget):
        try:
            self.store.save_profile(
                self.profile_name.get_text(),
                self.settings(),
                self.favorite.get_active(),
            )
            self.refresh_profiles()
            self.message.set_text(_("Perfil guardado."))
        except Exception as exc:
            self.error(exc)

    def refresh_profiles(self):
        self.profiles.remove_all()
        for child in self.quick.get_children():
            self.quick.remove(child)
        for name, data in self.store.profiles().items():
            self.profiles.append(name, name)
            if data.get("favorite"):
                self.quick.pack_start(
                    button(name, lambda _widget, n=name: self.load_profile(n)),
                    False,
                    False,
                    0,
                )
        self.profiles.set_active(0)
        self.quick.show_all()

    def load_profile(self, name):
        try:
            if not name:
                raise UserError("Elige un perfil guardado.")
            settings = PrintSettings.from_dict(self.store.profiles()[name]["settings"])
            self.advanced_toggle.set_active(True)
            self.advanced.apply(settings)
            self.color.set_active(settings.color)
            self.bn.set_active(not settings.color)
            self.copies.set_value(settings.copies)
            self.ranges.set_text(settings.pages)
            self.orientation.set_active_id(settings.orientation)
            self.notebook.set_current_page(0)
            self.message.set_text(
                _("Perfil aplicado. Revisa los ajustes antes de imprimir.")
            )
        except Exception as exc:
            self.error(exc)

    def refresh_history(self):
        for child in self.history_list.get_children():
            self.history_list.remove(child)
        totals = {False: 0, True: 0}
        for record in self.store.history():
            totals[record["color"]] += record["pages"] * record["copies"]
            row = Gtk.Box(spacing=10, margin=6)
            date = datetime.fromtimestamp(record["time"]).strftime("%d/%m/%Y %H:%M")
            row.pack_start(
                label(
                    f"{date} · {record['pages']} caras · {'Color' if record['color'] else 'B/N'}"
                ),
                True,
                True,
                0,
            )
            row.pack_start(
                button("Reimprimir", lambda _widget, r=record: self.reprint(r)),
                False,
                False,
                0,
            )
            self.history_list.add(row)
        self.totals.set_text(
            f"Últimos envíos: B/N {totals[False]} caras · Color {totals[True]} caras"
        )
        self.history_list.show_all()

    def reprint(self, record):
        if not self.service:
            self.error(UserError("Configura la impresora antes de reimprimir."))
            return
        self.task(lambda: self.service.reprint(record), self.print_done)

    def clear_history(self, _widget):
        if self.confirm(
            "¿Borrar los documentos guardados y su historial de este equipo?"
        ):
            self.store.clear_history()
            self.refresh_history()

    def build_jobs(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=20)
        self.notebook.append_page(scroll(box), label("Cola"))
        box.pack_start(
            button("Actualizar trabajos", self.refresh_jobs), False, False, 0
        )
        box.pack_start(
            label(
                "Solo se muestran tus trabajos. Prioridad coloca un trabajo pendiente antes de otros, si CUPS lo permite; no interrumpe una página que ya se imprime."
            ),
            False,
            False,
            0,
        )
        self.job_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.pack_start(self.job_list, False, False, 0)

    def refresh_jobs(self, _widget=None):
        if not self.backend:
            self.error(UserError("Configura la impresora primero."))
            return

        def done(jobs):
            for child in self.job_list.get_children():
                self.job_list.remove(child)
            for job, attrs in jobs.items():
                row = Gtk.Box(spacing=8)
                states = {
                    3: "Pendiente",
                    4: "Pausado",
                    5: "Imprimiendo",
                    6: "Detenido",
                    7: "Cancelado",
                    8: "Falló",
                    9: "Terminado",
                }
                row.pack_start(
                    label(
                        f"#{job} · {states.get(attrs.get('job-state'), 'Desconocido')}"
                    ),
                    True,
                    True,
                    0,
                )
                for action, title in [
                    ("hold", "Pausar"),
                    ("release", "Reanudar"),
                    ("first", "Prioridad"),
                    ("cancel", "Cancelar"),
                ]:
                    b = button(
                        title, lambda _widget, j=job, a=action: self.job_action(j, a)
                    )
                    b.set_sensitive(attrs.get("job-state", 9) < 7)
                    row.pack_start(b, False, False, 0)
                self.job_list.pack_start(row, False, False, 0)
            if not jobs:
                self.job_list.pack_start(label("No hay trabajos."), False, False, 0)
            self.job_list.show_all()

        self.task(lambda: self.backend.jobs(True), done)

    def job_action(self, job, action):
        if action == "cancel" and not self.confirm(
            "¿Cancelar este trabajo? Las páginas ya impresas se conservarán."
        ):
            return
        self.task(
            lambda: self.backend.action(job, action),
            lambda _widget: self.refresh_jobs(),
        )

    def build_device(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=20)
        self.notebook.append_page(scroll(box), label("Impresora y escáner"))
        box.pack_start(
            button("Crear informe de diagnóstico", self.report), False, False, 0
        )
        box.pack_start(
            label(
                "El informe reúne versiones, estado de CUPS, modelos y log de la app. No incluye documentos ni historial; oculta las URI de los dispositivos. Puedes revisarlo antes de compartirlo."
            ),
            False,
            False,
            0,
        )
        box.pack_start(
            label(
                "Mantenimiento: la app no envía comandos de limpieza no verificados. Epson Printer Utility ofrece prueba de inyectores y limpieza cuando es compatible. La alineación se realiza con el manual o la utilidad de Epson."
            ),
            False,
            False,
            0,
        )
        maintenance = button(
            "Abrir Epson Printer Utility", lambda _widget: self.open_utility()
        )
        maintenance.set_sensitive(shutil.which("epson-printer-utility") is not None)
        maintenance.set_tooltip_text(
            "Instala Epson Printer Utility desde Epson si no está disponible."
        )
        box.pack_start(maintenance, False, False, 0)
        box.pack_start(
            button(
                "Añadir acciones a Thunar",
                lambda _widget: self.task(desktop.thunar_actions),
            ),
            False,
            False,
            0,
        )
        box.pack_start(
            button(
                "Quitar acciones de Thunar",
                lambda _widget: self.task(lambda: desktop.thunar_actions(remove=True)),
            ),
            False,
            False,
            0,
        )
        self.scanners = combo([], "")
        box.pack_start(
            button("Detectar escáneres", self.find_scanners), False, False, 0
        )
        box.pack_start(self.scanners, False, False, 0)
        self.scan_color = check("Escanear en color")
        box.pack_start(self.scan_color, False, False, 0)
        self.scan_format = combo([("pdf", "PDF"), ("jpg", "JPG")], "pdf")
        box.pack_start(self.scan_format, False, False, 0)
        box.pack_start(
            button("Escanear y guardar", self.scan_document), False, False, 0
        )
        box.pack_start(
            button(
                "Copia rápida: escanear y abrir para imprimir",
                lambda _widget: self.scan_document(copy=True),
            ),
            False,
            False,
            0,
        )
        box.pack_start(
            label(
                "Si SANE no detecta la L3250, instala Epson Scan 2 desde Epson y úsalo para guardar un PDF; luego ábrelo aquí."
            ),
            False,
            False,
            0,
        )

    def open_utility(self):
        Gio.Subprocess.new(["epson-printer-utility"], Gio.SubprocessFlags.NONE)

    def report(self, _widget):
        target = self.choose_path("Guardar diagnóstico .tar.gz", save=True)
        if target:
            self.task(
                lambda: extras.diagnostics(target, self.store),
                lambda _widget: self.message.set_text(_("Informe guardado.")),
            )

    def find_scanners(self, _widget):
        def done(devices):
            self.scanners.remove_all()
            for device, name in devices.items():
                self.scanners.append(device, name)
            self.scanners.set_active(0)
            if not devices:
                self.message.set_text(
                    _("No se detectaron escáneres. Consulta la ayuda de Epson Scan 2.")
                )

        self.task(extras.scanners, done)

    def scan_document(self, _widget=None, copy=False):
        device = self.scanners.get_active_id()
        if not device:
            self.error(UserError("Detecta y selecciona un escáner primero."))
            return
        color = self.scan_color.get_active()
        fmt = "pdf" if copy else self.scan_format.get_active_id()
        target = (
            self.work / "copy.pdf"
            if copy
            else self.choose_path("Guardar escaneo", save=True)
        )
        if not target:
            return
        target = target.with_suffix("." + fmt)
        self.task(
            lambda: extras.scan(device, target, color, fmt == "pdf"), self.open_file
        )

    def poll_status(self):
        if self.closed:
            return False
        if self.busy or self.polling or not self.backend:
            return True
        queue = self.queues.get_active_id()
        if not queue:
            return True
        self.polling = True
        tracked = list(self.tracked)

        def load():
            attrs = self.backend.attributes(queue)
            states = {}
            for job in tracked:
                try:
                    states[job] = self.backend.job(job).get("job-state", 0)
                except Exception:
                    states[job] = 0
            return attrs, states

        future = self.pool.submit(load)

        def done():
            self.polling = False
            if self.closed:
                return False
            try:
                attrs, states = future.result()
                if self.tray:
                    self.tray_status.set_label(printer_status(attrs))
                self.status.set_text(
                    ("SIMULACIÓN · " if self.simulation else "") + printer_status(attrs)
                )
                self.ink.set_text(ink_status(attrs))
                for job, state in states.items():
                    if state >= 7:
                        self.tracked.discard(job)
                        self.notify(
                            (
                                _("Impresión terminada")
                                if state == 9
                                else _("El trabajo se detuvo")
                            ),
                            f"Trabajo {job}: "
                            + (
                                "terminado en CUPS; comprueba las hojas."
                                if state == 9
                                else "revisa la cola y la impresora."
                            ),
                        )
            except Exception:
                self.status.set_text(
                    _("No hay conexión con CUPS. Abre Configurar y reintenta.")
                )
            return False

        future.add_done_callback(lambda _widget: GLib.idle_add(done))
        return True

    def notify(self, title, message):
        try:
            gi.require_version("Notify", "0.7")
            from gi.repository import Notify

            Notify.init("Imprimir Fácil")
            Notify.Notification.new(title, message, "imprimirfacil").show()
        except Exception:
            LOG.info("Notificación de escritorio no disponible")

    def setup_tray(self):
        try:
            gi.require_version("AyatanaAppIndicator3", "0.1")
            from gi.repository import AyatanaAppIndicator3 as Indicator

            self.tray = Indicator.Indicator.new(
                "imprimirfacil",
                "imprimirfacil",
                Indicator.IndicatorCategory.APPLICATION_STATUS,
            )
            self.tray.set_status(Indicator.IndicatorStatus.ACTIVE)
            menu = Gtk.Menu()
            for title, callback in [
                ("Abrir Imprimir Fácil", self.present),
                ("Elegir archivo", self.choose_file),
            ]:
                item = Gtk.MenuItem(label=_(title))
                item.connect("activate", lambda _widget, cb=callback: cb())
                menu.append(item)
            self.tray_status = Gtk.MenuItem(label=_("Estado en la ventana principal"))
            self.tray_status.set_sensitive(False)
            menu.append(self.tray_status)
            menu.show_all()
            self.tray.set_menu(menu)
        except (ImportError, ValueError):
            LOG.info("Bandeja opcional no disponible; usa el lanzador del escritorio")

    def close_window(self, *_args):
        if self.busy:
            self.message.set_text(
                _("Espera a que termine la operación antes de cerrar.")
            )
            return True
        if self.pending and not self.confirm(
            "Queda una segunda pasada de dúplex pendiente. ¿Cerrar sin imprimirla?"
        ):
            return True
        self.closed = True
        GLib.source_remove(self.timer)
        self.pool.shutdown(wait=True, cancel_futures=True)
        self.temporary.cleanup()
        return False


def launch(
    source: Path | None = None,
    simulation: Path | None = None,
    store: Store | None = None,
) -> int:
    preferences = (store or Store()).settings()
    os.environ["LANGUAGE"] = preferences.get("language", "es_SV")
    source_locale = Path(__file__).resolve().parents[3] / "data/locale"
    gettext.bindtextdomain(
        "imprimirfacil",
        str(source_locale) if source_locale.is_dir() else "/usr/share/locale",
    )
    gettext.textdomain("imprimirfacil")
    app = Gtk.Application(
        application_id="org.imprimirfacil.Desktop",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )

    def activate(application):
        window = Window(application, store or Store(), simulation)
        window.present()
        if source:

            def open_when_ready():
                if window.busy:
                    return True
                window.open_file(source)
                return False

            GLib.timeout_add(200, open_when_ready)

    app.connect("activate", activate)
    return app.run([])
