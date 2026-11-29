import gettext
import json
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfWriter

from imprimirfacil.core import desktop, documents
from imprimirfacil.core.capabilities import Capabilities
from imprimirfacil.core.errors import UserError
from imprimirfacil.core.models import PrintSettings
from imprimirfacil.core.storage import Store


def test_combined_epson_media():
    caps = Capabilities.discover(
        "Ink/Ink: *COLOR MONO\nPageSize/Size: *A4 Letter\n"
        "MediaType/Media: *PLAIN_NORMAL PLAIN_DRAFT PLAIN_HIGH PGPHOTO_HIGH",
        {},
    )
    assert (
        caps.job_options(PrintSettings(quality="draft"))["MediaType"] == "PLAIN_DRAFT"
    )
    assert caps.rendering("photo", "glossy") == {"MediaType": "PGPHOTO_HIGH"}


def test_conflicting_driver_defaults_are_overridden():
    caps = Capabilities.discover(
        "ColorModel/Color: *RGB Gray",
        {"print-color-mode-supported": ["color", "monochrome"]},
    )
    assert caps.color(False) == {"print-color-mode": "monochrome", "ColorModel": "Gray"}


def test_image_pdf_tools_and_encrypted(pdf, tmp_path):
    image = tmp_path / "Foto ñ.png"
    Image.new("RGB", (180, 250), (10, 30, 250)).save(image)
    im_pdf = documents.image_pdf([image], tmp_path / "image.pdf", 1.2, 0.8)
    merged = documents.merge([pdf, im_pdf], tmp_path / "merged.pdf")
    assert len(documents.reader(merged).pages) == 6
    rotated = documents.rotate(merged, tmp_path / "rotated.pdf")
    assert documents.reader(rotated).pages[0].rotation == 90
    compressed = documents.compress(rotated, tmp_path / "compressed.pdf")
    assert len(documents.reader(compressed).pages) == 6
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("password")
    protected = tmp_path / "password.pdf"
    documents.write(writer, protected)
    with pytest.raises(UserError, match="contraseña"):
        documents.reader(protected)


def test_booklet_content_and_padding(pdf, tmp_path):
    prepared = documents.prepare(
        pdf, tmp_path / "booklet", PrintSettings(color=True, booklet=True, duplex=True)
    )
    pages = documents.reader(prepared).pages
    assert len(pages) == 4
    assert "Pagina 1" in pages[0].extract_text()
    assert "Pagina 2" in pages[1].extract_text()
    assert "Pagina 3" in pages[2].extract_text()
    assert (
        "Pagina 4" in pages[3].extract_text() and "Pagina 5" in pages[3].extract_text()
    )


def test_thunar_preserves_other_actions(tmp_path):
    path = tmp_path / "uca.xml"
    path.write_text(
        "<actions><action><name>Ajena</name><unique-id>other</unique-id></action></actions>"
    )
    desktop.thunar_actions(path=path)
    desktop.thunar_actions(path=path)
    text = path.read_text()
    assert text.count("<action>") == 3
    assert "Ajena" in text
    desktop.thunar_actions(remove=True, path=path)
    assert path.read_text().count("<action>") == 1
    path.write_text("bad XML")
    with pytest.raises(UserError):
        desktop.thunar_actions(path=path)
    assert path.read_text() == "bad XML"


def test_history_retention_and_privacy(pdf, tmp_path):
    store = Store(tmp_path / "c", tmp_path / "s")
    for i in range(22):
        store.record(pdf, PrintSettings(), "q", i, 5)
    assert len(store.history()) == 20
    assert len(list((store.state / "documents").glob("*.pdf"))) == 20
    assert "Documento" not in (store.state / "history.json").read_text()
    store.clear_history()
    assert store.history() == []
    assert not (store.state / "documents").exists()


def test_gettext_catalog():
    root = Path(__file__).resolve().parents[1]
    with (root / "data/locale/en/LC_MESSAGES/imprimirfacil.mo").open("rb") as stream:
        catalog = gettext.GNUTranslations(stream)
    assert catalog.gettext("Imprimir Fácil") == "Easy Print"
    assert isinstance(json.loads((root / "po/en.json").read_text()), dict)


def test_black_only_requires_grayscale_and_resolves_both_keys():
    caps = Capabilities.discover(
        "ColorModel/Color: *RGB Gray\nInkType/Ink: *Color Black", {}
    )
    assert caps.color(False, True) == {"InkType": "Black", "ColorModel": "Gray"}
    with pytest.raises(UserError, match="Blanco y Negro"):
        PrintSettings(color=True, black_only=True).validate()


def test_office_requires_network_isolation(tmp_path, monkeypatch):
    source = tmp_path / "document.docx"
    source.write_bytes(b"not processed without sandbox")
    monkeypatch.setattr(documents.shutil, "which", lambda _: None)
    with pytest.raises(UserError, match="bubblewrap"):
        documents.to_pdf(source, tmp_path / "office")


def test_office_actual_isolated_conversion(tmp_path):
    import shutil

    if not shutil.which("soffice") or not shutil.which("bwrap"):
        pytest.skip("Requiere LibreOffice y bubblewrap")
    source = tmp_path / "Texto ñ.rtf"
    source.write_text(r"{\rtf1\ansi Texto convertido sin red.}")
    result = documents.to_pdf(source, tmp_path / "office")
    assert (
        "Texto convertido sin red." in documents.reader(result).pages[0].extract_text()
    )
