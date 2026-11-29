from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from .backend import Backend
from .documents import duplex_files, prepare, reader
from .errors import UserError
from .models import PrintSettings
from .storage import Store

LOG = logging.getLogger(__name__)


@dataclass
class PendingDuplex:
    front_job: int
    back_pdf: Path
    full_pdf: Path
    queue: str
    options: dict[str, str]
    settings: PrintSettings
    sent: bool = False


class PrintService:
    def __init__(self, backend: Backend, store: Store):
        self.backend = backend
        self.store = store

    def print_document(
        self, source: Path, queue: str, settings: PrintSettings, work: Path
    ) -> int | PendingDuplex:
        # Validar capacidades ANTES de convertir o enviar cualquier página.
        options = self.backend.capabilities(queue).job_options(settings)
        pdf = prepare(source, work, settings)
        if settings.duplex:
            front, back = duplex_files(pdf, work, settings)
            job = self.backend.submit(queue, front, options)
            LOG.info("Dúplex: primera pasada enviada, trabajo %d", job)
            return PendingDuplex(job, back, pdf, queue, options, settings)
        job = self.backend.submit(queue, pdf, options)
        self.store.record(pdf, settings, queue, job, len(reader(pdf).pages))
        LOG.info("Trabajo %d enviado", job)
        return job

    def finish_duplex(self, pending: PendingDuplex, paper_ready: bool) -> int:
        if pending.sent:
            raise UserError(
                "Los reversos ya fueron enviados. Revisa la cola de impresión."
            )
        state = self.backend.job(pending.front_job).get("job-state", 0)
        if state in (7, 8):
            raise UserError(
                "La primera pasada fue cancelada o falló. Empieza de nuevo."
            )
        if state != 9:
            raise UserError(
                "Espera a que termine la primera pasada antes de girar el papel."
            )
        if not paper_ready:
            raise UserError(
                "Confirma que recogiste y colocaste las hojas para imprimir el reverso."
            )
        job = self.backend.submit(pending.queue, pending.back_pdf, pending.options)
        pending.sent = True
        self.store.record(
            pending.full_pdf,
            pending.settings,
            pending.queue,
            job,
            len(reader(pending.full_pdf).pages),
        )
        return job

    def reprint(self, record: dict) -> int:
        settings = PrintSettings.from_dict(record["settings"])
        if settings.duplex:
            raise UserError(
                "Para repetir dúplex manual, abre el archivo y usa el asistente de dos pasadas."
            )
        options = self.backend.capabilities(record["queue"]).job_options(settings)
        pdf = self.store.archived(record)
        job = self.backend.submit(record["queue"], pdf, options)
        self.store.record(pdf, settings, record["queue"], job, record["pages"])
        return job
