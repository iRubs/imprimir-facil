import pytest
from PIL import Image, ImageChops

from imprimirfacil.core.backend import SimulatedBackend
from imprimirfacil.core.documents import grayscale, prepare, preview, reader
from imprimirfacil.core.errors import UserError
from imprimirfacil.core.models import PrintSettings
from imprimirfacil.core.pages import (
    booklet_order,
    duplex_order,
    page_range,
    reorder_range,
)
from imprimirfacil.core.service import PendingDuplex, PrintService
from imprimirfacil.core.storage import Store


@pytest.mark.parametrize(
    "spec", ["0", "6", "3-1", "1,,2", "1;touch x", "-1", "1-999999999"]
)
def test_invalid_ranges(spec):
    with pytest.raises(UserError):
        page_range(spec, 5)


def test_ranges():
    assert page_range("1-3,2,5", 5) == [1, 2, 3, 5]
    assert page_range("", 5, "odd", True) == [5, 3, 1]
    assert reorder_range("3,1,3", 3) == [3, 1, 3]
    assert duplex_order(6) == ([1, 3, 5], [6, 4, 2])
    assert booklet_order(5) == [None, 1, 2, None, None, 3, 4, 5]


def test_profile_validation(tmp_path):
    store = Store(tmp_path / "config", tmp_path / "state")
    store.save_profile("Tareas B/N", PrintSettings(), True)
    assert (
        PrintSettings.from_dict(store.profiles()["Tareas B/N"]["settings"]).color
        is False
    )
    for data in [
        {"copies": 0},
        {"color": "false"},
        {"percent": float("nan")},
        {"unknown": 1},
    ]:
        with pytest.raises(UserError):
            PrintSettings.from_dict(data)


def test_layout(pdf, tmp_path):
    settings = PrintSettings(color=True, pages="1-3,5", nup=2, page_numbers=True)
    result = prepare(pdf, tmp_path / "layout", settings)
    assert len(reader(result).pages) == 2
    assert "Pagina 5" in reader(result).pages[1].extract_text()


def test_grayscale_real_pixels(pdf, tmp_path):
    gray = grayscale(pdf, tmp_path / "gris.pdf")
    image_path = preview(gray, tmp_path)
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        pixels = [
            rgb.getpixel((x, y)) for y in range(rgb.height) for x in range(rgb.width)
        ]
    assert any(r < 240 for r, _, _ in pixels)
    assert all(r == g == b for r, g, b in pixels)


def test_simulated_print(pdf, tmp_path):
    backend = SimulatedBackend(tmp_path / "spool")
    store = Store(tmp_path / "config", tmp_path / "state")
    service = PrintService(backend, store)
    job = service.print_document(
        pdf, backend.QUEUE, PrintSettings(pages="1-2"), tmp_path / "work"
    )
    assert job == 1
    assert backend.job(1)["options"]["print-color-mode"] == "monochrome"
    assert len(reader(backend.folder / "job-1.pdf").pages) == 2
    assert backend.job(1)["options"]["outputorder"] == "normal"
    raster = preview(backend.folder / "job-1.pdf", tmp_path)
    with Image.open(raster) as image:
        r, g, b = image.convert("RGB").split()
        assert ImageChops.difference(r, g).getbbox() is None
        assert ImageChops.difference(g, b).getbbox() is None
    assert len(store.history()) == 1
    assert service.reprint(store.history()[0]) == 2
    assert len(store.history()) == 2


def test_manual_duplex_state_machine(pdf, tmp_path):
    backend = SimulatedBackend(tmp_path / "spool")
    service = PrintService(backend, Store(tmp_path / "config", tmp_path / "state"))
    settings = PrintSettings(color=True, duplex=True)
    pending = service.print_document(pdf, backend.QUEUE, settings, tmp_path / "work")
    assert isinstance(pending, PendingDuplex)
    assert len(reader(pending.back_pdf).pages) == 3
    assert "Pagina 5" in reader(backend.folder / "job-1.pdf").pages[2].extract_text()
    with pytest.raises(UserError):
        service.finish_duplex(pending, False)
    original = backend.job
    backend.job = lambda job: {"job-state": 5}
    with pytest.raises(UserError):
        service.finish_duplex(pending, True)
    backend.job = original
    assert service.finish_duplex(pending, True) == 2
    with pytest.raises(UserError):
        service.finish_duplex(pending, True)
    assert "Pagina 4" in reader(backend.folder / "job-2.pdf").pages[1].extract_text()


def test_pdf_errors(tmp_path):
    path = tmp_path / "roto.pdf"
    path.write_text("not a pdf")
    with pytest.raises(UserError):
        reader(path)


def test_unsupported_color_is_refused():
    from imprimirfacil.core.capabilities import Capabilities

    caps = Capabilities.discover(
        "ColorModel/Color: *RGB Gray\nPageSize/Papel: *A4 Letter", {}
    )
    assert caps.color(False) == {"ColorModel": "Gray"}
    with pytest.raises(UserError):
        caps.color(False, True)
    assert caps.job_options(PrintSettings())["PageSize"] == "A4"
