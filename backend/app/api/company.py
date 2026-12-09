import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .. import projects_sync
from ..db import get_db
from ..models import (
    Challenge,
    Department,
    DeptAnalysis,
    Event,
    HRSettings,
    InterdeptRequest,
    LLMCall,
    Project,
)
from . import serial
from .deps import current_user

router = APIRouter(prefix="/api", tags=["empresa"], dependencies=[Depends(current_user)])


class ChallengeIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    prompt: str = Field(min_length=5, max_length=8000)
    context: str = Field(default="", max_length=8000)
    project_ids: list[int] = Field(default_factory=list, max_length=20)
    department_ids: list[int] = Field(default_factory=list, max_length=20)
    simulation: bool = False


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    repo_url: str = Field(default="", max_length=255)
    stage: str = Field(default="desarrollo", max_length=40)
    color: str = Field(default="#22d3ee", max_length=16)
    icon: str = Field(default="📦", max_length=16)
    active: bool = True
    repo_full_name: str = Field(default="", max_length=200)
    local_path: str = Field(default="", max_length=255)
    auto_sync: bool = True


class ImportIn(BaseModel):
    repos: list[str] = Field(max_length=100)
    analyze: bool = True


def _norm_repo(value: str) -> str:
    """Acepta usuario/repo o una URL de GitHub y devuelve usuario/repo."""
    v = value.strip().removesuffix(".git").rstrip("/")
    m = re.search(r"github\.com[/:]([\w.-]+/[\w.-]+)", v)
    if m:
        v = m.group(1)
    if v and not re.fullmatch(r"[\w.-]+/[\w.-]+", v):
        raise HTTPException(400, "Repositorio no válido: usa usuario/repo o la URL de GitHub")
    return v


def _apply_project(p: Project, body: ProjectIn) -> None:
    before = (p.repo_full_name or "", p.local_path or "")
    data = body.model_dump()
    if body.repo_full_name.strip():
        data["repo_full_name"] = _norm_repo(body.repo_full_name)
    elif "github.com" in (body.repo_url or ""):
        data["repo_full_name"] = _norm_repo(body.repo_url)
    else:
        data["repo_full_name"] = ""
    data["local_path"] = body.local_path.strip().strip("/")
    if ".." in data["local_path"].split("/"):
        raise HTTPException(400, "Carpeta no válida")
    if data["repo_full_name"] and not data["repo_url"]:
        data["repo_url"] = f"https://github.com/{data['repo_full_name']}"
    for k, v in data.items():
        setattr(p, k, v)
    if (p.repo_full_name, p.local_path) != before:
        p.last_commit, p.knowledge = "", ""
        p.sync_status = "cola" if (p.repo_full_name or p.local_path) else "nunca"


def _month_start() -> datetime:
    return datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    depts = db.scalars(select(Department).order_by(Department.sort_order)).all()
    settings = db.scalar(select(HRSettings).limit(1))
    month_cost = db.scalar(select(func.coalesce(func.sum(LLMCall.cost_usd), 0)).where(LLMCall.created_at >= _month_start()))
    counts = dict(db.execute(select(Challenge.status, func.count(Challenge.id)).group_by(Challenge.status)).all())
    pending = db.scalar(select(func.count(InterdeptRequest.id)).where(InterdeptRequest.status == "pendiente"))
    recent = db.scalars(select(Challenge).order_by(Challenge.id.desc()).limit(8)).all()
    # actividad por departamento (nº de análisis)
    activity = dict(db.execute(select(DeptAnalysis.department_id, func.count(DeptAnalysis.id))
                               .group_by(DeptAnalysis.department_id)).all())
    busy = set()
    for c in db.scalars(select(Challenge).where(Challenge.status == "running")):
        busy.update(c.selected_department_ids or [])
    return {
        "departments": [dict(serial.department(d), analyses=activity.get(d.id, 0), busy=d.id in busy) for d in depts],
        "month_cost": round(month_cost, 4),
        "budget": settings.monthly_budget_usd if settings else 0,
        "counts": counts,
        "pending_requests": pending,
        "recent": [serial.challenge_summary(c) for c in recent],
        "cost_series": _cost_series(db, 30),
    }


def _cost_series(db: Session, days: int) -> list[dict]:
    since = datetime.now(timezone.utc) - timedelta(days=days - 1)
    since = since.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = db.execute(select(LLMCall.created_at, LLMCall.cost_usd, LLMCall.tokens_in, LLMCall.tokens_out)
                      .where(LLMCall.created_at >= since)).all()
    buckets: dict[str, dict] = {}
    for i in range(days):
        d = (since + timedelta(days=i)).date().isoformat()
        buckets[d] = {"date": d, "cost": 0.0, "tokens": 0}
    for created, cost, tin, tout in rows:
        d = created.date().isoformat()
        if d in buckets:
            buckets[d]["cost"] += cost or 0
            buckets[d]["tokens"] += (tin or 0) + (tout or 0)
    return [dict(b, cost=round(b["cost"], 5)) for b in buckets.values()]


@router.get("/stats/costs")
def costs(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    names = {d.id: d.name for d in db.scalars(select(Department))}
    colors = {d.id: d.color for d in db.scalars(select(Department))}
    by_dept = db.execute(select(LLMCall.department_id, func.sum(LLMCall.cost_usd), func.count(LLMCall.id))
                         .where(LLMCall.created_at >= since).group_by(LLMCall.department_id)).all()
    by_model = db.execute(select(LLMCall.model_label, func.sum(LLMCall.cost_usd), func.sum(LLMCall.tokens_in),
                                 func.sum(LLMCall.tokens_out)).where(LLMCall.created_at >= since)
                          .group_by(LLMCall.model_label)).all()
    by_stage = db.execute(select(LLMCall.stage, func.sum(LLMCall.cost_usd), func.count(LLMCall.id))
                          .where(LLMCall.created_at >= since).group_by(LLMCall.stage)).all()
    return {
        "series": _cost_series(db, min(days, 90)),
        "by_department": [{"name": names.get(d, "Dirección"), "color": colors.get(d, "#94a3b8"), "cost": round(c or 0, 5),
                           "calls": n} for d, c, n in by_dept],
        "by_model": [{"model": m, "cost": round(c or 0, 5), "tokens_in": ti or 0, "tokens_out": to or 0}
                     for m, c, ti, to in by_model],
        "by_stage": [{"stage": s, "cost": round(c or 0, 5), "calls": n} for s, c, n in by_stage],
    }


# ------------------------------------------------------------- desafíos
@router.get("/challenges")
def list_challenges(status: str | None = None, project_id: int | None = None, limit: int = Query(50, le=200),
                    offset: int = 0, db: Session = Depends(get_db)):
    q = select(Challenge).order_by(Challenge.id.desc())
    if status:
        q = q.where(Challenge.status == status)
    rows = db.scalars(q).all()
    if project_id:
        rows = [c for c in rows if project_id in (c.project_ids or [])]
    return [serial.challenge_summary(c) for c in rows[offset:offset + limit]]


@router.post("/challenges", status_code=201)
def create_challenge(body: ChallengeIn, db: Session = Depends(get_db)):
    c = Challenge(title=body.title.strip(), prompt=body.prompt.strip(), context=body.context.strip(),
                  project_ids=body.project_ids, forced_department_ids=body.department_ids, simulation=body.simulation)
    db.add(c)
    db.flush()
    db.add(Event(challenge_id=c.id, kind="cola", message="Desafío en cola: el servidor lo analizará en segundo plano"))
    db.commit()
    return serial.challenge_summary(c)


@router.get("/challenges/{cid}")
def get_challenge(cid: int, after_event: int = 0, db: Session = Depends(get_db)):
    c = db.get(Challenge, cid)
    if c is None:
        raise HTTPException(404, "Desafío no encontrado")
    events = db.scalars(select(Event).where(Event.challenge_id == cid, Event.id > after_event).order_by(Event.id)).all()
    reqs = db.scalars(select(InterdeptRequest).where(InterdeptRequest.challenge_id == cid)).all()
    from ..models import Deliverable
    from .deliverables_api import serial as deliverable_serial
    dels = db.scalars(select(Deliverable).where(Deliverable.challenge_id == cid)).all()
    out = serial.challenge_summary(c)
    out.update({
        "prompt": c.prompt, "context": c.context, "router_reason": c.router_reason,
        "forced_department_ids": c.forced_department_ids or [],
        "analyses": [serial.analysis(a) for a in c.analyses],
        "events": [{"id": e.id, "kind": e.kind, "message": e.message, "department_id": e.department_id,
                    "agent_id": e.agent_id, "created_at": e.created_at} for e in events],
        "requests": [serial.request(r) for r in reqs],
        "deliverables": [deliverable_serial(d, db) for d in dels],
    })
    return out


@router.post("/challenges/{cid}/retry")
def retry_challenge(cid: int, db: Session = Depends(get_db)):
    c = db.get(Challenge, cid)
    if c is None:
        raise HTTPException(404, "Desafío no encontrado")
    if c.status in ("queued", "running"):
        raise HTTPException(409, "El desafío ya está en marcha")
    from ..models import Deliverable
    from .deliverables_api import delete_files_of_challenge
    delete_files_of_challenge(db, cid)
    db.execute(delete(Deliverable).where(Deliverable.challenge_id == cid))
    db.execute(delete(DeptAnalysis).where(DeptAnalysis.challenge_id == cid))
    db.execute(delete(InterdeptRequest).where(InterdeptRequest.challenge_id == cid,
                                              InterdeptRequest.status == "pendiente"))
    c.status, c.stage, c.progress, c.error, c.finished_at, c.attempts = "queued", "cola", 0.0, "", None, 0
    db.add(Event(challenge_id=cid, kind="cola", message="Relanzado: vuelve a la cola"))
    db.commit()
    return serial.challenge_summary(c)


@router.post("/challenges/{cid}/cancel")
def cancel_challenge(cid: int, db: Session = Depends(get_db)):
    c = db.get(Challenge, cid)
    if c is None:
        raise HTTPException(404, "Desafío no encontrado")
    if c.status != "queued":
        raise HTTPException(409, "Solo se pueden cancelar desafíos que aún están en cola")
    c.status, c.stage = "cancelled", "cancelado"
    db.commit()
    return serial.challenge_summary(c)


@router.delete("/challenges/{cid}")
def delete_challenge(cid: int, db: Session = Depends(get_db)):
    c = db.get(Challenge, cid)
    if c is None:
        raise HTTPException(404, "Desafío no encontrado")
    if c.status == "running":
        raise HTTPException(409, "Espera a que termine el análisis")
    from .deliverables_api import delete_files_of_challenge
    delete_files_of_challenge(db, cid)
    db.delete(c)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------- proyectos
@router.get("/projects")
def list_projects(db: Session = Depends(get_db)):
    rows = db.scalars(select(Project).order_by(Project.name)).all()
    counts: dict[int, int] = {}
    for ids in db.scalars(select(Challenge.project_ids)):
        for i in ids or []:
            counts[i] = counts.get(i, 0) + 1
    return [dict(serial.project(p), challenges=counts.get(p.id, 0)) for p in rows]


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, db: Session = Depends(get_db)):
    p = Project()
    _apply_project(p, body)
    db.add(p)
    db.commit()
    return serial.project(p)


@router.get("/projects/github/repos")
async def github_repos(owner: str = "", db: Session = Depends(get_db)):
    token = projects_sync.github_token(db)
    try:
        repos = await projects_sync.list_github_repos(token, owner.strip())
    except projects_sync.SyncError as exc:
        raise HTTPException(400, str(exc))
    linked = {(p.repo_full_name or "").lower(): p.name for p in db.scalars(select(Project))}
    for r in repos:
        r["linked_to"] = linked.get(r["full_name"].lower())
    return {"has_token": bool(token), "repos": repos}


@router.get("/projects/local-folders")
def local_folders():
    return {"root": str(projects_sync.PROJECTS_DIR), "folders": projects_sync.list_local_folders()}


@router.post("/projects/import")
def import_projects(body: ImportIn, db: Session = Depends(get_db)):
    """Crea un proyecto por repo, o enlaza el repo a un proyecto que ya se llame igual (p. ej. «Ganga»)."""
    by_name = {p.name.lower().replace(" ", ""): p for p in db.scalars(select(Project))}
    out = []
    for raw in body.repos:
        full = _norm_repo(raw)
        if not full:
            continue
        name = full.split("/")[1]
        p = db.scalar(select(Project).where(func.lower(Project.repo_full_name) == full.lower())) \
            or by_name.get(name.lower().replace("-", "").replace("_", ""))
        if p is None:
            p = Project(name=name, icon="📦", color="#22d3ee")
            db.add(p)
        if (p.repo_full_name or "").lower() != full.lower():
            p.last_commit, p.knowledge = "", ""
        p.repo_full_name, p.repo_url = full, f"https://github.com/{full}"
        p.sync_status = "cola" if body.analyze else "nunca"
        out.append(p)
    db.commit()
    return [serial.project(p) for p in out]


@router.get("/projects/{pid}")
def get_project(pid: int, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if p is None:
        raise HTTPException(404, "Proyecto no encontrado")
    return serial.project(p, full=True)


@router.post("/projects/{pid}/sync")
def sync_project(pid: int, force: bool = True, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if p is None:
        raise HTTPException(404, "Proyecto no encontrado")
    if not (p.repo_full_name or p.local_path):
        raise HTTPException(400, "Este proyecto no tiene repositorio ni carpeta asignados")
    if force:
        p.last_commit = ""
    p.sync_status, p.sync_error = "cola", ""
    db.commit()
    return serial.project(p)


@router.put("/projects/{pid}")
def update_project(pid: int, body: ProjectIn, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if p is None:
        raise HTTPException(404, "Proyecto no encontrado")
    _apply_project(p, body)
    db.commit()
    return serial.project(p)


@router.delete("/projects/{pid}")
def delete_project(pid: int, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if p is None:
        raise HTTPException(404, "Proyecto no encontrado")
    db.delete(p)
    db.commit()
    return {"ok": True}
