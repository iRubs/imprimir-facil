from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    path = tmp_path / "Documento ñ con espacios.pdf"
    c = Canvas(str(path))
    for i in range(1, 6):
        c.setFillColorRGB(1, 0.1, 0.2)
        c.rect(80, 80, 250, 250, fill=1)
        c.setFillColorRGB(0, 0, 0)
        c.drawString(80, 700, f"Pagina {i}")
        c.showPage()
    c.save()
    return path
