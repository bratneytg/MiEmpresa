"""Entregables: aprobar, descartar, ver y descargar. Nada se genera sin tu aprobación."""
import shutil
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import deliverables as dl
from ..db import get_db
from ..models import Challenge, Department, DeptAnalysis, Deliverable, Project, Proposal
from .deps import current_user

router = APIRouter(prefix="/api", tags=["entregables"])
auth = [Depends(current_user)]


class ApproveIn(BaseModel):
    kind: str | None = Field(default=None, pattern="^(informe|hoja|codigo)$")
    proposal_id: int | None = None
    project_id: int | None = None
    instructions: str = Field(default="", max_length=6000)


def serial(d: Deliverable, db: Session, full: bool = True) -> dict:
    c = db.get(Challenge, d.challenge_id)
    p = db.get(Proposal, d.proposal_id) if d.proposal_id else None
    pr = db.get(Project, d.project_id) if d.project_id else None
    out = {
        "id": d.id, "challenge_id": d.challenge_id, "challenge_title": c.title if c else "", "analysis_id": d.analysis_id,
        "department_id": d.department_id, "proposal_id": d.proposal_id,
        "proposal": {"title": p.title, "agent": (p.agent_snapshot or {}).get("name", ""),
                     "avatar_seed": (p.agent_snapshot or {}).get("avatar_seed", ""),
                     "is_maverick": (p.agent_snapshot or {}).get("is_maverick", False), "rank": p.rank} if p else None,
        "project": {"id": pr.id, "name": pr.name, "repo": pr.repo_full_name} if pr else None,
        "kind": d.kind, "kind_label": dl.KINDS.get(d.kind, d.kind), "status": d.status, "title": d.title, "plan": d.plan,
        "instructions": d.instructions, "summary": d.summary, "files": d.files or [], "pr_url": d.pr_url, "branch": d.branch,
        "error": d.error, "model_label": d.model_label, "cost_usd": round(d.cost_usd or 0, 5), "created_at": d.created_at,
        "approved_at": d.approved_at, "finished_at": d.finished_at,
    }
    if full:
        out["content_md"] = d.content_md
        out["preview"] = d.preview or {}
    return out


@router.get("/deliverables", dependencies=auth)
def list_deliverables(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Deliverable).order_by(Deliverable.id.desc())
    if status:
        q = q.where(Deliverable.status == status)
    return [serial(d, db, full=False) for d in db.scalars(q).all()[:200]]


@router.get("/deliverables/{did}", dependencies=auth)
def get_deliverable(did: int, db: Session = Depends(get_db)):
    d = db.get(Deliverable, did)
    if d is None:
        raise HTTPException(404, "Entregable no encontrado")
    return serial(d, db)


@router.post("/deliverables/{did}/approve", dependencies=auth)
def approve(did: int, body: ApproveIn, db: Session = Depends(get_db)):
    """Tu consentimiento: a partir de aquí el servidor genera el entregable (con coste de API)."""
    d = db.get(Deliverable, did)
    if d is None:
        raise HTTPException(404, "Entregable no encontrado")
    if d.status in ("aprobado", "generando"):
        raise HTTPException(409, "Ya se está generando")
    if body.proposal_id:
        p = db.get(Proposal, body.proposal_id)
        if p is None or p.analysis_id != d.analysis_id:
            raise HTTPException(400, "Esa propuesta no es de este departamento")
        d.proposal_id = p.id
        d.title = p.title[:250]
    if body.kind:
        d.kind = body.kind
    if body.project_id is not None:
        if body.project_id and db.get(Project, body.project_id) is None:
            raise HTTPException(400, "Proyecto no válido")
        d.project_id = body.project_id or None
    p = db.get(Proposal, d.proposal_id)
    dept = db.get(Department, d.department_id) if d.department_id else None
    project = db.get(Project, d.project_id) if d.project_id else None
    d.plan = dl.plan_text(d.kind, dept, p, project)
    d.instructions = body.instructions.strip()
    d.status, d.error, d.approved_at, d.finished_at = "aprobado", "", datetime.now(timezone.utc), None
    d.files, d.preview, d.pr_url, d.branch, d.summary, d.content_md = [], {}, "", "", "", ""
    db.commit()
    return serial(d, db)


@router.post("/deliverables/{did}/discard", dependencies=auth)
def discard(did: int, db: Session = Depends(get_db)):
    d = db.get(Deliverable, did)
    if d is None:
        raise HTTPException(404, "Entregable no encontrado")
    if d.status == "generando":
        raise HTTPException(409, "Espera a que termine")
    d.status = "descartado"
    db.commit()
    return serial(d, db)


@router.post("/analyses/{aid}/deliverable", dependencies=auth)
def propose_for_analysis(aid: int, db: Session = Depends(get_db)):
    """Para análisis anteriores a esta función: crea la propuesta de entregable."""
    an = db.get(DeptAnalysis, aid)
    if an is None or an.status != "done":
        raise HTTPException(400, "El análisis aún no ha terminado")
    dl.propose(an.challenge_id, aid)
    d = db.scalar(select(Deliverable).where(Deliverable.analysis_id == aid))
    if d is None:
        raise HTTPException(400, "Este análisis no tiene propuesta ganadora")
    return serial(d, db)


@router.post("/deliverables/{did}/files/{name}/link", dependencies=auth)
def file_link(did: int, name: str):
    if dl.file_path(did, name) is None:
        raise HTTPException(404, "Archivo no encontrado")
    return {"url": f"/api/files/{dl.download_token(did, name)}"}


@router.get("/files/{token}")
def download(token: str):
    """Descarga con enlace firmado de 10 minutos (sirve para el navegador del móvil, sin cabeceras)."""
    ref = dl.check_download_token(token)
    if ref is None:
        raise HTTPException(403, "Enlace caducado. Vuelve a pulsar descargar.")
    path = dl.file_path(*ref)
    if path is None:
        raise HTTPException(404, "Archivo no encontrado")
    return FileResponse(path, filename=path.name, media_type=dl._mime(path.name))


def delete_files_of_challenge(db: Session, cid: int) -> None:
    for d in db.scalars(select(Deliverable).where(Deliverable.challenge_id == cid)):
        shutil.rmtree(dl.FILES_DIR / str(d.id), ignore_errors=True)
