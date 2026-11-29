from __future__ import annotations

from imprimirfacil.core import setup
from imprimirfacil.core.documents import text_pdf
from imprimirfacil.core.errors import UserError
from imprimirfacil.core.models import PrintSettings

from .widgets import Gtk, button, combo, label, scroll


class Wizard(Gtk.Dialog):
    def __init__(self, owner):
        super().__init__(
            title="Configurar Imprimir Fácil", transient_for=owner, modal=True
        )
        self.owner = owner
        self.set_default_size(720, 660)
        self.add_button("Cerrar", Gtk.ResponseType.CLOSE)
        self.connect("response", lambda *_: self.destroy())
        self.connect("destroy", lambda *_: setattr(owner, "wizard", None))
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=20)
        self.get_content_area().pack_start(scroll(body), True, True, 0)
        body.pack_start(label("1 · Preparar el equipo"), False, False, 0)
        status = "\n".join(
            f"{'✓' if ok else '○'} {tool}" for tool, ok in setup.dependencies().items()
        )
        body.pack_start(label(status), False, False, 0)
        for bundle, title in [
            ("base", "Instalar herramientas de impresión"),
            ("office", "Instalar conversión de Word, Excel y PowerPoint"),
            ("escpr", "Instalar controlador ESC/P-R"),
            ("scan", "Instalar escaneo (opcional)"),
        ]:
            body.pack_start(
                button(title, lambda _widget, b=bundle: self.install(b)),
                False,
                False,
                0,
            )
        body.pack_start(
            button("Activar CUPS y detección de red", self.services), False, False, 0
        )
        body.pack_start(label("2 · Encontrar tu Epson L3250"), False, False, 0)
        body.pack_start(button("Detectar USB y red", self.detect), False, False, 0)
        self.source = combo([], "")
        self.device = combo([], "")
        self.model = combo(
            [("everywhere", "IPP Everywhere (solo si el dispositivo anuncia IPP)")],
            "everywhere",
        )
        for title, widget in [
            ("Impresora ya instalada", self.source),
            ("Dispositivo nuevo", self.device),
            ("Controlador para dispositivo nuevo", self.model),
        ]:
            body.pack_start(label(title), False, False, 0)
            body.pack_start(widget, False, False, 0)
        body.pack_start(
            button("Añadir dispositivo nuevo", self.add_device), False, False, 0
        )
        body.pack_start(button("Crear colas / Reparar", self.queues), False, False, 0)
        body.pack_start(label("3 · Probar y comprobar"), False, False, 0)
        body.pack_start(
            label(
                "Las colas permiten elegir B/N o color desde el navegador. Sus ajustes son valores predeterminados: revisa también la selección de color en el navegador."
            ),
            False,
            False,
            0,
        )
        body.pack_start(
            button("Imprimir página de prueba en B/N", self.test_page), False, False, 0
        )
        body.pack_start(
            button("La página salió bien · terminar", self.finish), False, False, 0
        )
        body.pack_start(
            button("Eliminar colas creadas por la app…", self.remove), False, False, 0
        )
        self.result = label(
            "Enciende la impresora. Si usas Wi-Fi, conecta ambos equipos a la misma red."
        )
        body.pack_start(self.result, False, False, 0)
        self.show_all()

    def show_result(self, data):
        self.result.set_text(
            data.get("message", "") + "\n" + "\n".join(data.get("skipped", []))
        )
        self.owner.refresh_printers()

    def install(self, bundle):
        try:
            explanation = setup.dependency_explanation(bundle)
            if self.owner.confirm(explanation):
                self.owner.task(
                    lambda: setup.privileged("install", bundle), self.show_result
                )
        except Exception as exc:
            self.owner.error(exc)

    def services(self, _widget):
        if self.owner.confirm(
            "Se activarán CUPS y Avahi ahora y al iniciar el equipo. Se pedirá autorización."
        ):
            self.owner.task(lambda: setup.privileged("services"), self.show_result)

    def detect(self, _widget=None):
        def done(data):
            for widget in (self.source, self.device, self.model):
                widget.remove_all()
            for name, attrs in data["printers"].items():
                self.source.append(name, attrs.get("printer-info", name))
            for uri, attrs in data["devices"].items():
                self.device.append(uri, attrs.get("device-info", uri))
            self.model.append("everywhere", "IPP Everywhere (si anuncia IPP)")
            for name, description in data["models"].items():
                self.model.append(name, description)
            for widget in (self.source, self.device, self.model):
                widget.set_active(0)
            self.result.set_text(
                "Elige la impresora instalada y pulsa Crear colas. Si no existe, selecciona el dispositivo y el controlador para añadirla."
                + "\n"
                + "\n".join(data.get("warnings", []))
            )

        self.owner.task(setup.discover, done)

    def add_device(self, _widget):
        uri, model = self.device.get_active_id(), self.model.get_active_id()
        if not uri or not model:
            self.owner.error(
                UserError("Detecta y elige un dispositivo y su controlador.")
            )
            return
        self.owner.task(lambda: setup.privileged("add", uri, model), self.show_result)

    def queues(self, _widget):
        source = self.source.get_active_id()
        if not source:
            self.owner.error(
                UserError("Detecta y selecciona primero la impresora instalada.")
            )
            return
        self.owner.task(lambda: setup.privileged("queues", source), self.show_result)

    def remove(self, _widget):
        if self.owner.confirm(
            "Se eliminarán las colas virtuales registradas por la app. No se eliminará la impresora física. Las colas con trabajos pendientes se conservarán."
        ):
            self.owner.task(lambda: setup.privileged("remove"), self.show_result)

    def test_page(self, _widget):
        queue = self.owner.queues.get_active_id()
        if not queue or not self.owner.service:
            self.owner.error(UserError("Configura y selecciona una impresora primero."))
            return
        source = self.owner.work / "test-page.txt"
        source.write_text(
            "Imprimir Fácil — Prueba B/N\n\nTexto negro: á é í ó ú ñ\n\n"
            "Comprueba que el texto sea legible y sin cortes.\n"
            "Para comprobar el navegador imprime también un PDF con colores desde Firefox o Chrome "
            "usando la cola Blanco y Negro. Esto no es una prueba de inyectores.\n",
            encoding="utf-8",
        )
        folder = self.owner.work / "wizard-test"
        folder.mkdir(exist_ok=True)

        def work():
            target = text_pdf(source, folder / "test.pdf")
            return self.owner.service.print_document(
                target, queue, PrintSettings(), folder
            )

        self.owner.task(work, self.owner.print_done)
        self.result.set_text(
            "Comprueba la hoja impresa. Si el texto salió bien, pulsa terminar."
        )

    def finish(self, _widget):
        self.owner.store.update(setup_done=True)
        self.destroy()
