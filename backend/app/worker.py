"""Worker en segundo plano: reclama desafíos en cola y los analiza en el servidor.

Uso:  python -m app.worker
Puede haber varios workers en paralelo (con PostgreSQL); cada uno reclama filas de forma atómica.
"""
from __future__ import annotations

import asyncio
import logging
import os
import signal
import socket
from datetime import datetime, timezone

from sqlalchemy import select, update

from . import config
from .db import init_db, session_scope
from .engine import run_challenge
from .models import Challenge, Event, Project
from . import deliverables
from .projects_sync import claim_project, sync_project
from .seed import seed

log = logging.getLogger("miempresa.worker")
WORKER_ID = f"{socket.gethostname()}-{os.getpid()}"


def recover_interrupted() -> None:
    """Desafíos que estaban en marcha cuando se paró el worker (p. ej. por una actualización):
    se vuelven a poner en cola desde cero, hasta 3 intentos."""
    from sqlalchemy import delete

    from .models import DeptAnalysis, InterdeptRequest

    with session_scope() as db:
        rows = db.scalars(select(Challenge).where(Challenge.status == "running")).all()
        for c in rows:
            if (c.attempts or 0) < 3:
                db.execute(delete(DeptAnalysis).where(DeptAnalysis.challenge_id == c.id))
                db.execute(delete(InterdeptRequest).where(InterdeptRequest.challenge_id == c.id,
                                                          InterdeptRequest.status == "pendiente"))
                c.status, c.stage, c.progress, c.error = "queued", "cola", 0.0, ""
                db.add(Event(challenge_id=c.id, kind="cola", message="El servidor se reinició: el análisis vuelve a empezar"))
            else:
                c.status, c.stage = "error", "error"
                c.error = "Se interrumpió varias veces por reinicios del servidor. Puedes relanzarlo."
                db.add(Event(challenge_id=c.id, kind="error", message=c.error))


def recover_projects() -> None:
    with session_scope() as db:
        for p in db.scalars(select(Project).where(Project.sync_status == "analizando")):
            p.sync_status = "cola"


def claim_next() -> int | None:
    with session_scope() as db:
        cid = db.scalar(select(Challenge.id).where(Challenge.status == "queued").order_by(Challenge.id).limit(1))
        if cid is None:
            return None
        res = db.execute(
            update(Challenge)
            .where(Challenge.id == cid, Challenge.status == "queued")
            .values(status="running", stage="enrutado", locked_by=WORKER_ID,
                    locked_at=datetime.now(timezone.utc), attempts=Challenge.attempts + 1)
        )
        return cid if res.rowcount == 1 else None


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    init_db()
    with session_scope() as db:
        seed(db)
    recover_interrupted()
    recover_projects()
    deliverables.recover()
    sem = asyncio.Semaphore(config.WORKER_CONCURRENCY)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows
            pass
    tasks: set[asyncio.Task] = set()
    log.info("Worker %s listo (concurrencia %s)", WORKER_ID, config.WORKER_CONCURRENCY)

    async def handle(cid: int):
        async with sem:
            log.info("Analizando desafío %s", cid)
            await run_challenge(cid)
            log.info("Desafío %s terminado", cid)

    project_task: asyncio.Task | None = None
    deliverable_task: asyncio.Task | None = None

    async def handle_deliverable(did: int):
        log.info("Generando entregable %s", did)
        await deliverables.generate(did)

    async def handle_project(pid: int):
        log.info("Analizando proyecto %s", pid)
        try:
            await sync_project(pid)
        except Exception:  # noqa: BLE001
            log.exception("Fallo al analizar el proyecto %s", pid)

    while not stop.is_set():
        claimed = False
        if deliverable_task is None or deliverable_task.done():
            did = deliverables.claim()
            if did is not None:
                deliverable_task = asyncio.create_task(handle_deliverable(did))
                tasks.add(deliverable_task)
                deliverable_task.add_done_callback(tasks.discard)
        if project_task is None or project_task.done():
            pid = claim_project()
            if pid is not None:
                project_task = asyncio.create_task(handle_project(pid))
                tasks.add(project_task)
                project_task.add_done_callback(tasks.discard)
        if not sem.locked():
            cid = claim_next()
            if cid is not None:
                claimed = True
                t = asyncio.create_task(handle(cid))
                tasks.add(t)
                t.add_done_callback(tasks.discard)
        if not claimed:
            try:
                await asyncio.wait_for(stop.wait(), timeout=config.WORKER_POLL_SECONDS)
            except asyncio.TimeoutError:
                pass
    log.info("Parando: esperando %s análisis en curso", len(tasks))
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
