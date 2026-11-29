from types import SimpleNamespace

import pytest

from imprimirfacil.core import admin
from imprimirfacil.core.capabilities import Capabilities
from imprimirfacil.core.errors import UserError
from imprimirfacil.core.queues import MARKER, plans
from imprimirfacil.core.storage import atomic_json


def test_queue_collision_is_never_overwritten(tmp_path, monkeypatch):
    caps = Capabilities.discover("ColorModel/Color: *RGB Gray", {})
    queue_plans, _ = plans("Epson-L3250", "usb://EPSON/L3250", caps)
    attrs = {"device-uri": "usb://EPSON/L3250", "printer-make-and-model": "Epson L3250"}
    backend = SimpleNamespace(
        attributes=lambda _: attrs,
        capabilities=lambda _: caps,
        printers=lambda: {queue_plans[0].name: attrs},
    )
    commands = []
    monkeypatch.setattr(admin, "run", lambda args: commands.append(args))
    with pytest.raises(UserError, match="ajena"):
        admin.setup_queues(backend, "Epson-L3250", tmp_path / "registry.json")
    assert commands == []


def test_removal_refuses_pending_jobs_then_removes_owned(tmp_path, monkeypatch):
    registry = tmp_path / "registry.json"
    name = "IF-L3250-abc-BN"
    record = {"token": "abc", "uri": "usb://EPSON/L3250"}
    atomic_json(registry, {name: record})
    attrs = {"device-uri": record["uri"], "printer-location": MARKER + "abc"}
    conn = SimpleNamespace(
        getJobs=lambda **kw: {
            1: {"job-printer-uri": "ipp://localhost/printers/" + name}
        }
    )
    backend = SimpleNamespace(
        printers=lambda: {name: attrs}, attributes=lambda _: attrs, connection=conn
    )
    commands = []
    monkeypatch.setattr(admin, "run", lambda args: commands.append(args))
    with pytest.raises(UserError, match="pendientes"):
        admin.remove_queues(backend, registry)
    assert not commands
    conn.getJobs = lambda **kw: {}
    admin.remove_queues(backend, registry)
    assert commands == [["lpadmin", "-h", "localhost", "-x", name]]
    assert registry.read_text().strip() == "{}"


def test_safely_builds_commands_and_repair(tmp_path, monkeypatch):
    source = "Epson-L3250"
    caps = Capabilities.discover("ColorModel/Color: *RGB Gray", {})
    attrs = {
        "device-uri": "usb://EPSON/L3250?serial=123",
        "printer-make-and-model": "Epson L3250",
    }
    printers = {source: attrs}
    conn = SimpleNamespace()

    def ppd(name):
        path = tmp_path / "source.ppd"
        path.write_text('*PPD-Adobe: "4.3"')
        return str(path)

    conn.getPPD = ppd
    defaults = {}

    def command(args):
        name = args[args.index("-p") + 1]
        if "-v" in args:
            printers[name] = {
                "device-uri": args[args.index("-v") + 1],
                "printer-location": args[args.index("-L") + 1],
            }
        for i, arg in enumerate(args[:-1]):
            if arg == "-o" and args[i + 1].startswith("ColorModel="):
                defaults[name] = {"ColorModel": args[i + 1].split("=", 1)[1]}
        return ""

    def capabilities(name):
        if name == source:
            return caps
        return Capabilities(choices=caps.choices, defaults=defaults.get(name, {}))

    backend = SimpleNamespace(
        attributes=lambda name: printers[name],
        capabilities=capabilities,
        printers=lambda: printers,
        connection=conn,
    )
    monkeypatch.setattr(admin, "run", command)
    registry = tmp_path / "registry.json"
    result = admin.setup_queues(backend, source, registry)
    assert len(result["created"]) == 2
    result2 = admin.setup_queues(backend, source, registry)
    assert result2["created"] == result["created"]
