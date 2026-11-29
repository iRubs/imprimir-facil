"""Prueba GTK real optativa: IMPRIMIRFACIL_TEST_GTK=1 pytest tests/test_ui.py."""

import os
import time

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("IMPRIMIRFACIL_TEST_GTK") != "1", reason="Necesita una sesión GTK"
)


def wait_until(condition, Gtk, timeout=15):
    limit = time.monotonic() + timeout
    while time.monotonic() < limit:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("La operación GTK no terminó a tiempo")


def test_simple_and_advanced_flow(pdf, tmp_path, caplog):
    from gi.repository import Gio

    from imprimirfacil.core.storage import Store
    from imprimirfacil.ui.app import Gtk, Window

    assert Gtk.init_check()[0]
    app = Gtk.Application(
        application_id="org.imprimirfacil.Test", flags=Gio.ApplicationFlags.NON_UNIQUE
    )
    app.register(None)
    window = Window(
        app, Store(tmp_path / "config", tmp_path / "state"), tmp_path / "spool"
    )
    wait_until(lambda: not window.busy, Gtk)
    assert window.service is not None
    assert not window.advanced.widget.get_visible()
    window.open_file(pdf)
    wait_until(lambda: not window.busy, Gtk)
    assert window.count == 5
    assert window.source == pdf
    window.print_clicked()
    wait_until(lambda: not window.busy, Gtk)
    assert len(window.store.history()) == 1
    window.advanced_toggle.set_active(True)
    window.advanced.controls["nup"].set_active_id("2")
    window.advanced.controls["watermark"].set_text("Prueba ñ")
    window.result_preview()
    wait_until(lambda: not window.busy, Gtk)
    assert window.count == 3
    window.profile_name.set_text("Tareas B/N")
    window.favorite.set_active(True)
    window.save_profile(None)
    assert len(window.quick.get_children()) == 1
    window.refresh_jobs()
    wait_until(lambda: not window.busy, Gtk)
    assert len(window.job_list.get_children()) == 1
    window.advanced_toggle.set_active(False)
    assert window.settings().nup == 1
    window.result_preview()
    wait_until(lambda: not window.busy, Gtk)
    screenshot = os.getenv("IMPRIMIRFACIL_SCREENSHOT")
    if screenshot:
        # Captura de esta ventana GTK, no del resto del escritorio.
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        # Esperar al primer frame real antes de dibujar la captura.
        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            time.sleep(0.01)
        import cairo

        surface = cairo.ImageSurface(
            cairo.FORMAT_ARGB32,
            window.get_allocated_width(),
            window.get_allocated_height(),
        )
        window.draw(cairo.Context(surface))
        surface.write_to_png(screenshot)
    assert not [record for record in caplog.records if record.levelname == "ERROR"]
    window.close()
    wait_until(lambda: window.closed, Gtk)
    window.destroy()
