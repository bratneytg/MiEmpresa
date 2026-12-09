"""RRHH: plantilla (departamentos y agentes), modelos, claves API, ajustes y solicitudes interdepartamentales.

Ningún agente tiene acceso a estas rutas: solo el usuario autenticado.
"""
import re
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..llm import ANTHROPIC_VERSION, KEY_PROVIDERS
from ..llm import PROVIDERS as LLM_PROVIDERS
from .. import plans
from ..models import (
    Agent,
    ApiKey,
    Challenge,
    Department,
    Event,
    HRSettings,
    InterdeptRequest,
    ModelConfig,
)
from ..security import decrypt_secret, encrypt_secret
from ..seed import ARCHETYPES, LAB_NOTE

AGENT_NAMES = {
    "analista": ["Aria", "Kepler", "Minerva", "Turing", "Curie"],
    "estratega": ["Atlas", "Sun Tzu", "Vega", "Orión", "Hipatia"],
    "disruptivo": ["Chispa", "Fénix", "Picasso", "Rayo", "Banksy", "Nikola"],
}
from . import serial
from .deps import current_user

router = APIRouter(prefix="/api/hr", tags=["rrhh"], dependencies=[Depends(current_user)])

PROVIDERS = set(LLM_PROVIDERS)
EFFORTS = {"", "minimal", "low", "medium", "high"}


class DepartmentIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    slug: str | None = Field(default=None, max_length=40)
    icon: str = Field(default="🏢", max_length=16)
    color: str = Field(default="#6366f1", max_length=16)
    mission: str = Field(default="", max_length=2000)
    importance: str = Field(default="media", pattern="^(alta|media|baja)$")
    moderator_model_id: int | None = None
    deliverable_kind: str = Field(default="informe", pattern="^(informe|hoja|codigo)$")
    executor_model_id: int | None = None
    active: bool = True
    sort_order: int = 0
    create_default_agents: bool = True
    # Plantilla del equipo al crear: estandar (analista, estratega, disruptivo) | laboratorio (todos disruptivos)
    composition: str = Field(default="estandar", pattern="^(estandar|laboratorio)$")
    n_agents: int = Field(default=3, ge=1, le=5)
    mix_providers: bool = True


class AgentIn(BaseModel):
    department_id: int
    name: str = Field(min_length=1, max_length=80)
    role_title: str = Field(default="Especialista", max_length=120)
    archetype: str = Field(default="analista", max_length=40)
    profile: str = Field(default="", max_length=4000)
    is_maverick: bool = False
    temperature: float = Field(default=0.7, ge=0, le=1)
    model_id: int | None = None
    api_key_id: int | None = None
    active: bool = True
    sort_order: int = 0


class ModelIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    provider: str
    model_name: str = Field(min_length=1, max_length=120)
    base_url: str = Field(default="", max_length=255)
    price_in: float = Field(default=0, ge=0)
    price_out: float = Field(default=0, ge=0)
    max_tokens: int = Field(default=1500, ge=200, le=32000)
    reasoning_effort: str = ""
    tier: str = Field(default="", max_length=15)
    default_key_id: int | None = None
    active: bool = True


class KeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    provider: str
    value: str = Field(min_length=8, max_length=500)


class SettingsIn(BaseModel):
    router_model_id: int | None = None
    moderator_model_id: int | None = None
    default_agent_model_id: int | None = None
    debate_rounds: int = Field(default=1, ge=0, le=3)
    parallel_proposals: bool = True
    max_departments: int = Field(default=2, ge=1, le=10)
    monthly_budget_usd: float = Field(default=5.0, ge=0)
    company_context: str = Field(default="", max_length=6000)
    language: str = Field(default="español", max_length=20)


class ApproveIn(BaseModel):
    extra_context: str = Field(default="", max_length=4000)
    simulation: bool = False


def _slugify(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "departamento"


# ---------------------------------------------------------------- plantilla
@router.get("/archetypes")
def archetypes():
    return [{"key": k, "text": v} for k, v in ARCHETYPES.items()]


@router.get("/departments")
def departments(db: Session = Depends(get_db)):
    return [serial.department(d) for d in db.scalars(select(Department).order_by(Department.sort_order))]


@router.post("/departments", status_code=201)
def create_department(body: DepartmentIn, db: Session = Depends(get_db)):
    slug = _slugify(body.slug or body.name)
    if db.scalar(select(Department).where(Department.slug == slug)):
        raise HTTPException(409, "Ya existe un departamento con ese identificador")
    s = db.scalar(select(HRSettings).limit(1))
    d = Department(slug=slug, name=body.name, icon=body.icon, color=body.color, mission=body.mission,
                   importance=body.importance, moderator_model_id=body.moderator_model_id,
                   deliverable_kind=body.deliverable_kind, executor_model_id=body.executor_model_id,
                   active=body.active, sort_order=body.sort_order)
    db.add(d)
    db.flush()
    if body.create_default_agents:
        n = body.n_agents
        if body.composition == "laboratorio":
            roles = ["disruptivo"] * n
        else:
            base = ["analista", "estratega", "disruptivo"]
            roles = (base + ["analista", "estratega"])[:n] if n >= 3 else ["analista", "disruptivo"][:n]
        if body.mix_providers:
            team, moderator = plans.team_models(db, body.importance, n)
            d.moderator_model_id = d.moderator_model_id or moderator.id
            model_ids = [m.id for m in team]
        else:
            model_ids = [s.default_agent_model_id if s else None] * n
        used: set[str] = set()
        for i, arch in enumerate(roles):
            name = next((x for x in AGENT_NAMES[arch] if x not in used), f"{arch.title()} {i + 1}")
            used.add(name)
            lab = body.composition == "laboratorio"
            title = {"analista": "Analista", "estratega": "Estratega", "disruptivo": "Pensador alternativo"}[arch]
            db.add(Agent(department_id=d.id, name=name, role_title=f"{title} de {body.name}", archetype=arch,
                         profile=ARCHETYPES[arch] + (LAB_NOTE if lab else ""), is_maverick=arch == "disruptivo",
                         temperature=1.0 if arch == "disruptivo" else (0.4 if arch == "analista" else 0.7),
                         model_id=model_ids[i], avatar_seed=f"{slug}-{name}", sort_order=i))
    db.commit()
    db.refresh(d)
    return serial.department(d)


@router.put("/departments/{did}")
def update_department(did: int, body: DepartmentIn, db: Session = Depends(get_db)):
    d = db.get(Department, did)
    if d is None:
        raise HTTPException(404, "Departamento no encontrado")
    if body.moderator_model_id and db.get(ModelConfig, body.moderator_model_id) is None:
        raise HTTPException(400, "Modelo no válido")
    d.name, d.icon, d.color, d.mission, d.active, d.sort_order = (body.name, body.icon, body.color, body.mission,
                                                                  body.active, body.sort_order)
    d.importance, d.moderator_model_id = body.importance, body.moderator_model_id
    if body.executor_model_id and db.get(ModelConfig, body.executor_model_id) is None:
        raise HTTPException(400, "Modelo no válido")
    d.deliverable_kind, d.executor_model_id = body.deliverable_kind, body.executor_model_id
    db.commit()
    return serial.department(d)


@router.delete("/departments/{did}")
def delete_department(did: int, db: Session = Depends(get_db)):
    d = db.get(Department, did)
    if d is None:
        raise HTTPException(404, "Departamento no encontrado")
    for a in list(d.agents):
        db.delete(a)
    db.delete(d)
    db.commit()
    return {"ok": True}


def _check_refs(db: Session, body: AgentIn) -> None:
    if db.get(Department, body.department_id) is None:
        raise HTTPException(400, "Departamento no válido")
    if body.model_id and db.get(ModelConfig, body.model_id) is None:
        raise HTTPException(400, "Modelo no válido")
    if body.api_key_id and db.get(ApiKey, body.api_key_id) is None:
        raise HTTPException(400, "Clave no válida")


@router.post("/agents", status_code=201)
def create_agent(body: AgentIn, db: Session = Depends(get_db)):
    _check_refs(db, body)
    data = body.model_dump()
    if not data["profile"]:
        data["profile"] = ARCHETYPES.get(body.archetype, "")
    a = Agent(**data, avatar_seed=f"{body.department_id}-{body.name}-{datetime.now().timestamp():.0f}")
    db.add(a)
    db.commit()
    return serial.agent(a)


@router.put("/agents/{aid}")
def update_agent(aid: int, body: AgentIn, db: Session = Depends(get_db)):
    a = db.get(Agent, aid)
    if a is None:
        raise HTTPException(404, "Agente no encontrado")
    _check_refs(db, body)
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    db.commit()
    return serial.agent(a)


@router.delete("/agents/{aid}")
def delete_agent(aid: int, db: Session = Depends(get_db)):
    a = db.get(Agent, aid)
    if a is None:
        raise HTTPException(404, "Agente no encontrado")
    db.delete(a)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ modelos
@router.get("/models")
def models(db: Session = Depends(get_db)):
    return [serial.model_cfg(m) for m in db.scalars(select(ModelConfig).order_by(ModelConfig.id))]


def _validate_model(db: Session, body: ModelIn) -> None:
    if body.provider not in PROVIDERS:
        raise HTTPException(400, "Proveedor no válido")
    if body.reasoning_effort not in EFFORTS:
        raise HTTPException(400, "Esfuerzo no válido")
    if body.provider == "openai_compatible" and not body.base_url.startswith("https://") \
            and not body.base_url.startswith("http://localhost") and not body.base_url.startswith("http://127.0.0.1"):
        raise HTTPException(400, "La URL base debe usar https (o localhost)")
    if body.default_key_id and db.get(ApiKey, body.default_key_id) is None:
        raise HTTPException(400, "Clave no válida")


@router.post("/models", status_code=201)
def create_model(body: ModelIn, db: Session = Depends(get_db)):
    _validate_model(db, body)
    m = ModelConfig(**body.model_dump())
    db.add(m)
    db.commit()
    return serial.model_cfg(m)


@router.put("/models/{mid}")
def update_model(mid: int, body: ModelIn, db: Session = Depends(get_db)):
    m = db.get(ModelConfig, mid)
    if m is None:
        raise HTTPException(404, "Modelo no encontrado")
    _validate_model(db, body)
    for k, v in body.model_dump().items():
        setattr(m, k, v)
    db.commit()
    return serial.model_cfg(m)


@router.delete("/models/{mid}")
def delete_model(mid: int, db: Session = Depends(get_db)):
    m = db.get(ModelConfig, mid)
    if m is None:
        raise HTTPException(404, "Modelo no encontrado")
    in_use = db.scalar(select(func.count(Agent.id)).where(Agent.model_id == mid))
    if in_use:
        raise HTTPException(409, f"Lo usan {in_use} agente(s). Cámbiales el modelo antes de borrarlo.")
    db.delete(m)
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------- claves API
@router.get("/keys")
def keys(db: Session = Depends(get_db)):
    rows = db.scalars(select(ApiKey).order_by(ApiKey.id)).all()
    usage = {k.id: db.scalar(select(func.count(Agent.id)).where(Agent.api_key_id == k.id)) for k in rows}
    return [dict(serial.api_key(k), agents=usage[k.id]) for k in rows]


@router.post("/keys", status_code=201)
def create_key(body: KeyIn, db: Session = Depends(get_db)):
    if body.provider not in KEY_PROVIDERS:
        raise HTTPException(400, "Proveedor no válido")
    value = body.value.strip()
    k = ApiKey(name=body.name, provider=body.provider, encrypted_value=encrypt_secret(value), last4=value[-4:])
    db.add(k)
    db.commit()
    return serial.api_key(k)


@router.delete("/keys/{kid}")
def delete_key(kid: int, db: Session = Depends(get_db)):
    k = db.get(ApiKey, kid)
    if k is None:
        raise HTTPException(404, "Clave no encontrada")
    db.delete(k)
    db.commit()
    return {"ok": True}


@router.post("/keys/{kid}/test")
async def test_key(kid: int, base_url: str = "", db: Session = Depends(get_db)):
    """Comprueba la clave sin gastar tokens (lista los modelos del proveedor)."""
    k = db.get(ApiKey, kid)
    if k is None:
        raise HTTPException(404, "Clave no encontrada")
    value = decrypt_secret(k.encrypted_value)
    if value is None:
        raise HTTPException(500, "No se pudo descifrar la clave (¿cambió MIEMPRESA_VAULT_KEY?)")
    async with httpx.AsyncClient(timeout=20) as c:
        if k.provider == "anthropic":
            r = await c.get("https://api.anthropic.com/v1/models",
                            headers={"x-api-key": value, "anthropic-version": ANTHROPIC_VERSION})
        elif k.provider == "github":
            r = await c.get("https://api.github.com/user", headers={"authorization": f"Bearer {value}",
                                                                    "accept": "application/vnd.github+json"})
            if r.status_code == 200:
                return {"ok": True, "detail": f"Token válido (usuario {r.json().get('login')})"}
        else:
            base = base_url or LLM_PROVIDERS.get(k.provider, {}).get("base_url", "")
            if not base.startswith("https://"):
                return {"ok": False, "detail": "Indica la URL base https del proveedor para probarla"}
            r = await c.get(base.rstrip("/") + "/models", headers={"authorization": f"Bearer {value}"})
    if r.status_code == 200:
        data = r.json().get("data", [])
        ids = [m.get("id") for m in data][:30]
        return {"ok": True, "detail": "Clave válida", "models": ids}
    return {"ok": False, "detail": f"El proveedor respondió {r.status_code}"}


@router.get("/providers")
def providers():
    return [{"key": k, "label": v["label"], "base_url": v["base_url"]} for k, v in LLM_PROVIDERS.items()] + \
        [{"key": "github", "label": "GitHub (lectura de repos)", "base_url": "", "key_only": True}]


# ------------------------------------------------------------ plan de modelos
@router.get("/plan")
def get_plan(db: Session = Depends(get_db)):
    have = {k.provider for k in db.scalars(select(ApiKey))}
    catalog = [{"key": k, "label": v[0], "provider": v[1], "model_name": v[2], "price_in": v[3], "price_out": v[4],
                "reasoning_effort": v[6], "tier": v[7]} for k, v in plans.CATALOG.items()]
    needed = sorted({v[1] for v in plans.CATALOG.values()})
    return {"rows": plans.plan_preview(), "catalog": catalog,
            "missing_keys": [p for p in needed if p not in have],
            "labels": {k: v["label"] for k, v in LLM_PROVIDERS.items()}}


@router.post("/plan/apply")
def apply_plan(db: Session = Depends(get_db)):
    return plans.apply_plan(db)


@router.get("/estimate")
def estimate(db: Session = Depends(get_db)):
    return plans.estimate(db)


# ----------------------------------------------------------------- ajustes
@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    s = db.scalar(select(HRSettings).limit(1))
    return {k: getattr(s, k) for k in SettingsIn.model_fields}


@router.put("/settings")
def put_settings(body: SettingsIn, db: Session = Depends(get_db)):
    s = db.scalar(select(HRSettings).limit(1))
    for field in ("router_model_id", "moderator_model_id", "default_agent_model_id"):
        mid = getattr(body, field)
        if mid and db.get(ModelConfig, mid) is None:
            raise HTTPException(400, "Modelo no válido")
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    db.commit()
    return {k: getattr(s, k) for k in SettingsIn.model_fields}


@router.post("/apply-model-to-all")
def apply_model_to_all(model_id: int, include_mavericks: bool = True, db: Session = Depends(get_db)):
    if db.get(ModelConfig, model_id) is None:
        raise HTTPException(400, "Modelo no válido")
    n = 0
    for a in db.scalars(select(Agent)):
        if a.is_maverick and not include_mavericks:
            continue
        a.model_id = model_id
        n += 1
    db.commit()
    return {"updated": n}


# ----------------------------------------------------------- solicitudes
@router.get("/requests")
def list_requests(status: str | None = None, db: Session = Depends(get_db)):
    q = select(InterdeptRequest).order_by(InterdeptRequest.id.desc())
    if status:
        q = q.where(InterdeptRequest.status == status)
    out = []
    for r in db.scalars(q):
        d = serial.request(r)
        c = db.get(Challenge, r.challenge_id)
        d["challenge_title"] = c.title if c else ""
        out.append(d)
    return out


@router.post("/requests/{rid}/approve")
def approve_request(rid: int, body: ApproveIn, db: Session = Depends(get_db)):
    r = db.get(InterdeptRequest, rid)
    if r is None:
        raise HTTPException(404, "Solicitud no encontrada")
    if r.status != "pendiente":
        raise HTTPException(409, "La solicitud ya está resuelta")
    origin = db.get(Challenge, r.challenge_id)
    to_dept = db.get(Department, r.to_department_id) if r.to_department_id else None
    from_dept = db.get(Department, r.from_department_id) if r.from_department_id else None
    if origin is None or to_dept is None:
        raise HTTPException(409, "El desafío o el departamento ya no existen")
    # Contexto: solo el resumen del departamento que pregunta, no todo su análisis.
    from_analysis = next((a for a in origin.analyses if a.department_id == r.from_department_id), None)
    ctx = [f"Consulta de {from_dept.name if from_dept else 'otro departamento'} sobre el desafío «{origin.title}».",
           f"Desafío original: {origin.prompt}"]
    if from_analysis and from_analysis.recommendation:
        ctx.append(f"Recomendación de {from_dept.name if from_dept else 'ese departamento'}: {from_analysis.recommendation}")
    if r.reason:
        ctx.append(f"Motivo de la consulta: {r.reason}")
    if body.extra_context:
        ctx.append(f"Nota del fundador: {body.extra_context}")
    c = Challenge(title=f"Consulta a {to_dept.name}: {origin.title}"[:200], prompt=r.question, context="\n".join(ctx),
                  project_ids=origin.project_ids or [], forced_department_ids=[to_dept.id],
                  simulation=body.simulation or origin.simulation, origin_request_id=r.id)
    db.add(c)
    db.flush()
    db.add(Event(challenge_id=c.id, kind="cola", message=f"Solicitud aprobada desde RRHH: consulta a {to_dept.name}"))
    r.status, r.resolved_at, r.resulting_challenge_id = "aprobada", datetime.now(timezone.utc), c.id
    db.commit()
    return {"request": serial.request(r), "challenge": serial.challenge_summary(c)}


@router.post("/requests/{rid}/reject")
def reject_request(rid: int, db: Session = Depends(get_db)):
    r = db.get(InterdeptRequest, rid)
    if r is None:
        raise HTTPException(404, "Solicitud no encontrada")
    if r.status != "pendiente":
        raise HTTPException(409, "La solicitud ya está resuelta")
    r.status, r.resolved_at = "rechazada", datetime.now(timezone.utc)
    db.commit()
    return serial.request(r)
