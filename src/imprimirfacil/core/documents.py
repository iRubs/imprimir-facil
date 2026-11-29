from __future__ import annotations

import io
import math
import shutil
import textwrap
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps, UnidentifiedImageError
from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .errors import UserError
from .models import PAPER, PrintSettings
from .pages import booklet_order, duplex_order, page_range
from .system import local_file, run

IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
OFFICE_TYPES = {
    ".doc",
    ".docx",
    ".odt",
    ".xls",
    ".xlsx",
    ".ods",
    ".ppt",
    ".pptx",
    ".odp",
    ".rtf",
}
SUPPORTED = {".pdf", ".txt"} | IMAGE_TYPES | OFFICE_TYPES


def font() -> str:
    path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    if not path.exists():
        path = Path("/usr/share/fonts/TTF/DejaVuSans.ttf")
    if path.exists():
        if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("DejaVu", str(path)))
        return "DejaVu"
    return "Helvetica"


def reader(path: Path) -> PdfReader:
    try:
        pdf = PdfReader(str(local_file(path)), strict=False)
        if pdf.is_encrypted and not pdf.decrypt(""):
            raise UserError(
                "El PDF tiene contraseña. Guarda una copia sin contraseña para imprimirla."
            )
        if not pdf.pages:
            raise UserError("El documento no tiene páginas.")
        return pdf
    except UserError:
        raise
    except Exception as exc:
        raise UserError(
            "No puedo abrir este PDF. Puede estar dañado; vuelve a guardarlo."
        ) from exc


def write(writer: PdfWriter, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as stream:
        writer.write(stream)
    return target


def select_pages(source: Path, target: Path, pages: list[int]) -> Path:
    pdf = reader(source)
    writer = PdfWriter()
    for page in pages:
        if not 1 <= page <= len(pdf.pages):
            raise UserError("La selección contiene una página que no existe.")
        writer.add_page(pdf.pages[page - 1])
    return write(writer, target)


def image_pdf(
    paths: list[Path], target: Path, brightness: float = 1, contrast: float = 1
) -> Path:
    canvas = Canvas(str(target))
    for path in paths:
        try:
            with Image.open(local_file(path)) as original:
                image = ImageOps.exif_transpose(original).convert("RGB")
                image = ImageEnhance.Brightness(image).enhance(brightness)
                image = ImageEnhance.Contrast(image).enhance(contrast)
                w, h = image.size
                # 150 ppp; el tamaño final lo controla la imposición, no los EXIF.
                width, height = w * 72 / 150, h * 72 / 150
                canvas.setPageSize((width, height))
                canvas.drawImage(ImageReader(image), 0, 0, width, height)
                canvas.showPage()
        except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
            raise UserError(
                "No puedo abrir esta imagen. Prueba guardarla como PNG o JPG."
            ) from exc
    canvas.save()
    return target


def text_pdf(source: Path, target: Path) -> Path:
    try:
        text = source.read_text(encoding="utf-8-sig")
    except UnicodeError as exc:
        raise UserError("Guarda el archivo de texto con codificación UTF-8.") from exc
    canvas = Canvas(str(target), pagesize=PAPER["A4"])
    canvas.setFont(font(), 11)
    y = 800
    for line in text.splitlines():
        for part in textwrap.wrap(line.expandtabs(4), 85) or [""]:
            if y < 45:
                canvas.showPage()
                canvas.setFont(font(), 11)
                y = 800
            canvas.drawString(40, y, part)
            y -= 15
    canvas.save()
    return target


def to_pdf(source: Path, work: Path, settings: PrintSettings | None = None) -> Path:
    source = local_file(source)
    work.mkdir(parents=True, exist_ok=True)
    ext = source.suffix.lower()
    target = work / "converted.pdf"
    if ext == ".pdf":
        reader(source)
        return source
    if ext in IMAGE_TYPES:
        settings = settings or PrintSettings()
        return image_pdf([source], target, settings.brightness, settings.contrast)
    if ext == ".txt":
        return text_pdf(source, target)
    if ext in OFFICE_TYPES:
        # Perfil exclusivo: no se conecta a una instancia abierta de LibreOffice.
        profile = work / "office-profile"
        profile.mkdir(exist_ok=True)
        (profile / "user").mkdir(exist_ok=True)
        (profile / "user/registrymodifications.xcu").write_text(
            '<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry">'
            '<item oor:path="/org.openoffice.Office.Common/Security/Scripting">'
            '<prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>'
            "</item></oor:items>",
            encoding="utf-8",
        )
        # Copia con nombre controlado evita opciones maliciosas o colisiones de nombres.
        incoming = work / ("document" + ext)
        shutil.copyfile(source, incoming)
        if not shutil.which("bwrap"):
            raise UserError(
                "Para convertir Office sin acceso a Internet falta bubblewrap. "
                "Instálalo desde Configurar o exporta el documento como PDF."
            )
        run(
            [
                "bwrap",
                "--unshare-net",
                "--unshare-pid",
                "--unshare-ipc",
                "--die-with-parent",
                "--ro-bind",
                "/",
                "/",
                "--proc",
                "/proc",
                "--dev",
                "/dev",
                "--tmpfs",
                "/tmp",
                "--tmpfs",
                "/run",
                "--bind",
                str(work.resolve()),
                str(work.resolve()),
                "--setenv",
                "HOME",
                str(profile.resolve()),
                "--unsetenv",
                "DBUS_SESSION_BUS_ADDRESS",
                "--unsetenv",
                "DISPLAY",
                "--unsetenv",
                "WAYLAND_DISPLAY",
                "--",
                "soffice",
                f"-env:UserInstallation={profile.resolve().as_uri()}",
                "--headless",
                "--nologo",
                "--nodefault",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                str(work.resolve()),
                str(incoming.resolve()),
            ],
            timeout=180,
        )
        result = work / "document.pdf"
        if not result.exists():
            raise UserError(
                "LibreOffice no pudo convertir el documento. Guárdalo como PDF."
            )
        reader(result)
        return result
    raise UserError("Formato no compatible. Guarda el archivo como PDF o imagen.")


def grayscale(source: Path, target: Path) -> Path:
    run(
        [
            "gs",
            "-q",
            "-dSAFER",
            "-dBATCH",
            "-dNOPAUSE",
            "-sDEVICE=pdfwrite",
            "-sColorConversionStrategy=Gray",
            "-dProcessColorModel=/DeviceGray",
            "-dOverrideICC",
            "-dCompatibilityLevel=1.4",
            f"-sOutputFile={target.resolve()}",
            "-f",
            str(source.resolve()),
        ],
        timeout=180,
    )
    reader(target)
    return target


def preview(source: Path, work: Path, page: int = 1) -> Path:
    count = len(reader(source).pages)
    if not 1 <= page <= count:
        raise UserError("Esa página no existe.")
    prefix = work / f"preview-{page}"
    run(
        [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-singlefile",
            "-scale-to",
            "1100",
            "-png",
            str(source.resolve()),
            str(prefix.resolve()),
        ]
    )
    return prefix.with_suffix(".png")


def overlay(page: PageObject, settings: PrintSettings, number: int) -> None:
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    stream = io.BytesIO()
    canvas = Canvas(stream, pagesize=(w, h))
    canvas.setFont(font(), 10)
    canvas.drawCentredString(w / 2, h - 18, settings.header)
    canvas.drawCentredString(w / 2, 18, settings.footer)
    if settings.page_numbers:
        canvas.drawRightString(w - 20, 18, str(number))
    if settings.watermark:
        canvas.saveState()
        canvas.setFillAlpha(0.20)
        canvas.translate(w / 2, h / 2)
        canvas.rotate(35)
        canvas.setFont(font(), 36)
        canvas.drawCentredString(0, 0, settings.watermark)
        canvas.restoreState()
    if settings.watermark_image:
        image = local_file(settings.watermark_image)
        canvas.saveState()
        canvas.setFillAlpha(0.18)
        canvas.drawImage(
            str(image),
            w / 4,
            h / 4,
            width=w / 2,
            height=h / 2,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )
        canvas.restoreState()
    canvas.save()
    page.merge_page(PdfReader(stream).pages[0])


def impose(source: Path, target: Path, settings: PrintSettings) -> Path:
    settings.validate()
    pdf = reader(source)
    working = PdfWriter()
    chosen: list[PageObject | None] = []
    for index in page_range(
        settings.pages, len(pdf.pages), settings.parity, settings.reverse
    ):
        page = working.add_page(pdf.pages[index - 1])
        page.transfer_rotation_to_content()
        overlay(page, settings, index)
        chosen.append(page)
    nup = 2 if settings.booklet else settings.nup
    if settings.booklet:
        chosen = [chosen[i - 1] if i else None for i in booklet_order(len(chosen))]
    w, h = PAPER[settings.paper]
    if settings.orientation == "landscape" or settings.booklet:
        w, h = max(w, h), min(w, h)
    cols, rows = {1: (1, 1), 2: (2, 1), 4: (2, 2), 6: (2, 3), 9: (3, 3)}[nup]
    margin = settings.margin_mm * 72 / 25.4
    cell_w, cell_h = (w - 2 * margin) / cols, (h - 2 * margin) / rows
    if min(cell_w, cell_h) <= 0:
        raise UserError("El margen no deja espacio para imprimir. Reduce los márgenes.")
    writer = PdfWriter()
    for start in range(0, len(chosen), nup):
        sheet = writer.add_blank_page(width=w, height=h)
        for i, page in enumerate(chosen[start : start + nup]):
            if page is None:
                continue
            pw, ph = float(page.mediabox.width), float(page.mediabox.height)
            factor = min(cell_w / pw, cell_h / ph)
            if settings.scale == "actual":
                factor = 1.0
            elif settings.scale == "percent":
                factor = settings.percent / 100
            x = margin + (i % cols) * cell_w + (cell_w - pw * factor) / 2
            y = h - margin - (i // cols + 1) * cell_h + (cell_h - ph * factor) / 2
            transform = (
                Transformation()
                .translate(-float(page.mediabox.left), -float(page.mediabox.bottom))
                .scale(factor)
                .translate(x, y)
            )
            # Recorta al área de cada celda para que tamaño real no invada otra página.
            piece_writer = PdfWriter()
            piece = piece_writer.add_blank_page(width=w, height=h)
            piece.merge_transformed_page(page, transform)
            piece.cropbox.lower_left = (
                margin + (i % cols) * cell_w,
                h - margin - (i // cols + 1) * cell_h,
            )
            piece.cropbox.upper_right = (
                margin + (i % cols + 1) * cell_w,
                h - margin - (i // cols) * cell_h,
            )
            sheet.merge_page(piece)
            if settings.border:
                border_stream = io.BytesIO()
                c = Canvas(border_stream, pagesize=(w, h))
                c.rect(
                    margin + (i % cols) * cell_w,
                    h - margin - (i // cols + 1) * cell_h,
                    cell_w,
                    cell_h,
                )
                c.save()
                sheet.merge_page(PdfReader(border_stream).pages[0])
    if settings.duplex and len(writer.pages) % 2:
        writer.add_blank_page(width=w, height=h)
    return write(writer, target)


def prepare(source: Path, work: Path, settings: PrintSettings) -> Path:
    settings.validate()
    if (
        settings.brightness != 1 or settings.contrast != 1
    ) and source.suffix.lower() not in IMAGE_TYPES:
        raise UserError(
            "Brillo y contraste se aplican a imágenes. Abre una imagen o restáuralos a 1."
        )
    pdf = to_pdf(source, work, settings)
    result = impose(pdf, work / "layout.pdf", settings)
    if not settings.color:
        result = grayscale(result, work / "grayscale.pdf")
    return result


def duplex_files(
    source: Path, work: Path, settings: PrintSettings
) -> tuple[Path, Path]:
    count = len(reader(source).pages)
    fronts, backs = duplex_order(count, settings.reverse_back)
    front = select_pages(source, work / "fronts.pdf", fronts)
    back = select_pages(source, work / "backs.pdf", backs)
    if settings.flip == "short":
        pdf = reader(back)
        writer = PdfWriter()
        for page in pdf.pages:
            writer.add_page(page.rotate(180))
        back = write(writer, work / "backs-short.pdf")
    return front, back


def merge(paths: list[Path], target: Path) -> Path:
    if not paths:
        raise UserError("Elige al menos un archivo PDF.")
    writer = PdfWriter()
    for path in paths:
        for page in reader(path).pages:
            writer.add_page(page)
    return write(writer, target)


def rotate(source: Path, target: Path, degrees: int = 90) -> Path:
    if degrees not in (90, 180, 270):
        raise UserError("Elige rotación de 90, 180 o 270 grados.")
    writer = PdfWriter()
    for page in reader(source).pages:
        writer.add_page(page.rotate(degrees))
    return write(writer, target)


def compress(source: Path, target: Path) -> Path:
    run(
        [
            "gs",
            "-q",
            "-dSAFER",
            "-dBATCH",
            "-dNOPAUSE",
            "-sDEVICE=pdfwrite",
            "-dPDFSETTINGS=/ebook",
            f"-sOutputFile={target.resolve()}",
            "-f",
            str(source.resolve()),
        ],
        timeout=180,
    )
    reader(target)
    return target


def logical_sheets(pages: int, settings: PrintSettings) -> int:
    return math.ceil(pages / (2 if settings.duplex else 1)) * settings.copies
