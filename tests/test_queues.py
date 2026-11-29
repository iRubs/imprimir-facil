import pytest

from imprimirfacil.core.capabilities import Capabilities
from imprimirfacil.core.errors import UserError
from imprimirfacil.core.queues import MARKER, owned, plans, queue_name


def test_dynamic_queue_plan():
    caps = Capabilities.discover(
        "ColorModel/Color: *RGB Gray\nQuality/Calidad: *Normal Draft High\n"
        "MediaType/Papel: *Plain Glossy",
        {},
    )
    result, skipped = plans("Epson-L3250", "usb://EPSON/L3250", caps)
    assert len(result) == 4
    assert not skipped
    assert result[0].options["ColorModel"] == "Gray"
    assert result[2].options["Quality"] == "Draft"
    assert result[3].options["MediaType"] == "Glossy"


def test_unsupported_features_never_claimed():
    caps = Capabilities.discover("ColorModel/Color: *RGB Gray", {})
    result, skipped = plans("L3250", "socket://printer", caps)
    assert len(result) == 2
    assert len(skipped) == 2


def test_ownership_requires_root_record_and_live_identity():
    rec = {"token": "abc", "uri": "usb://EPSON/L3250"}
    attrs = {"printer-location": MARKER + "abc", "device-uri": rec["uri"]}
    assert owned("IF-L3250-123-BN", attrs, rec)
    assert not owned("IF-L3250-123-BN", attrs, {})
    assert not owned("IF-L3250-123-BN", {**attrs, "device-uri": "usb://other"}, rec)
    assert not owned("Other", attrs, rec)


@pytest.mark.parametrize("name", ["-p", "../x", "x y", "x;rm", "x/ñ"])
def test_queue_name_boundary(name):
    with pytest.raises(UserError):
        queue_name(name)
