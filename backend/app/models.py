from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- usuarios ---
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    device: Mapped[str] = mapped_column(String(120), default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    ip: Mapped[str] = mapped_column(String(64), index=True)
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


# ------------------------------------------------------- RRHH: estructura ---
class ApiKey(Base):
    """Bóveda: el valor se guarda cifrado (Fernet) y nunca se devuelve por la API."""

    __tablename__ = "api_keys"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    provider: Mapped[str] = mapped_column(String(40))  # anthropic | openai | google | deepseek | openai_compatible | github
    encrypted_value: Mapped[str] = mapped_column(Text)
    last4: Mapped[str] = mapped_column(String(8))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ModelConfig(Base):
    __tablename__ = "model_configs"
    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(80))
    provider: Mapped[str] = mapped_column(String(40))  # anthropic | openai | google | deepseek | openai_compatible | simulacion
    model_name: Mapped[str] = mapped_column(String(120))
    base_url: Mapped[str] = mapped_column(String(255), default="")
    price_in: Mapped[float] = mapped_column(Float, default=0.0)  # USD por millón de tokens
    price_out: Mapped[float] = mapped_column(Float, default=0.0)
    max_tokens: Mapped[int] = mapped_column(Integer, default=1500)
    # Esfuerzo de razonamiento (OpenAI/Gemini/DeepSeek): "", minimal, low, medium, high. Más esfuerzo = más tokens.
    reasoning_effort: Mapped[str] = mapped_column(String(10), default="")
    tier: Mapped[str] = mapped_column(String(15), default="")  # economico | equilibrado | potente
    default_key_id: Mapped[int | None] = mapped_column(ForeignKey("api_keys.id", ondelete="SET NULL"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Department(Base):
    __tablename__ = "departments"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    icon: Mapped[str] = mapped_column(String(16), default="🏢")
    color: Mapped[str] = mapped_column(String(16), default="#6366f1")
    mission: Mapped[str] = mapped_column(Text, default="")
    importance: Mapped[str] = mapped_column(String(10), default="media")  # alta | media | baja
    # Qué produce el departamento cuando apruebas su solución: informe | hoja | codigo
    deliverable_kind: Mapped[str] = mapped_column(String(15), default="informe")
    # Modelo que redacta/implementa el entregable (vacío = el del agente ganador)
    executor_model_id: Mapped[int | None] = mapped_column(ForeignKey("model_configs.id", ondelete="SET NULL"), nullable=True)
    # Moderador propio (p. ej. uno mejor para Legal/Finanzas y uno barato para Soporte). Vacío = el de Ajustes.
    moderator_model_id: Mapped[int | None] = mapped_column(ForeignKey("model_configs.id", ondelete="SET NULL"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    agents: Mapped[list["Agent"]] = relationship(back_populates="department", order_by="Agent.sort_order")


class Agent(Base):
    __tablename__ = "agents"
    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(80))
    role_title: Mapped[str] = mapped_column(String(120))
    archetype: Mapped[str] = mapped_column(String(40), default="analista")  # analista | estratega | disruptivo | otro
    profile: Mapped[str] = mapped_column(Text, default="")
    is_maverick: Mapped[bool] = mapped_column(Boolean, default=False)
    temperature: Mapped[float] = mapped_column(Float, default=0.7)
    model_id: Mapped[int | None] = mapped_column(ForeignKey("model_configs.id", ondelete="SET NULL"), nullable=True)
    api_key_id: Mapped[int | None] = mapped_column(ForeignKey("api_keys.id", ondelete="SET NULL"), nullable=True)
    avatar_seed: Mapped[str] = mapped_column(String(40), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    department: Mapped[Department] = relationship(back_populates="agents")


class HRSettings(Base):
    __tablename__ = "hr_settings"
    id: Mapped[int] = mapped_column(primary_key=True)
    router_model_id: Mapped[int | None] = mapped_column(ForeignKey("model_configs.id", ondelete="SET NULL"), nullable=True)
    moderator_model_id: Mapped[int | None] = mapped_column(ForeignKey("model_configs.id", ondelete="SET NULL"), nullable=True)
    default_agent_model_id: Mapped[int | None] = mapped_column(ForeignKey("model_configs.id", ondelete="SET NULL"), nullable=True)
    debate_rounds: Mapped[int] = mapped_column(Integer, default=1)
    # Los agentes preparan sus propuestas a la vez (rápido) o en cadena viendo las anteriores (más variadas)
    parallel_proposals: Mapped[bool] = mapped_column(Boolean, default=True)
    max_departments: Mapped[int] = mapped_column(Integer, default=2)
    monthly_budget_usd: Mapped[float] = mapped_column(Float, default=5.0)
    company_context: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(String(20), default="español")
    # Mejoras de datos ya aplicadas en esta instalación (para no repetirlas si borras algo)
    upgrades: Mapped[list] = mapped_column(JSON, default=list)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="")
    repo_url: Mapped[str] = mapped_column(String(255), default="")
    stage: Mapped[str] = mapped_column(String(40), default="desarrollo")
    color: Mapped[str] = mapped_column(String(16), default="#22d3ee")
    icon: Mapped[str] = mapped_column(String(16), default="📦")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Conocimiento del proyecto para los agentes (se genera leyendo GitHub o una carpeta del servidor)
    repo_full_name: Mapped[str] = mapped_column(String(200), default="")  # usuario/repo
    local_path: Mapped[str] = mapped_column(String(255), default="")  # carpeta dentro de /proyectos (solo lectura)
    knowledge: Mapped[str] = mapped_column(Text, default="")  # ficha técnica generada (markdown)
    file_tree: Mapped[str] = mapped_column(Text, default="")
    languages: Mapped[dict] = mapped_column(JSON, default=dict)
    last_commit: Mapped[str] = mapped_column(String(64), default="")
    last_commit_msg: Mapped[str] = mapped_column(Text, default="")
    sync_status: Mapped[str] = mapped_column(String(20), default="nunca")  # nunca|cola|analizando|listo|error
    sync_error: Mapped[str] = mapped_column(Text, default="")
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    auto_sync: Mapped[bool] = mapped_column(Boolean, default=True)
    sync_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)


# ------------------------------------------------------------- desafíos ---
class Challenge(Base):
    __tablename__ = "challenges"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    prompt: Mapped[str] = mapped_column(Text)
    context: Mapped[str] = mapped_column(Text, default="")
    project_ids: Mapped[list] = mapped_column(JSON, default=list)
    forced_department_ids: Mapped[list] = mapped_column(JSON, default=list)
    selected_department_ids: Mapped[list] = mapped_column(JSON, default=list)
    router_reason: Mapped[str] = mapped_column(Text, default="")
    simulation: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|done|error|cancelled
    stage: Mapped[str] = mapped_column(String(30), default="cola")
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    error: Mapped[str] = mapped_column(Text, default="")
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    origin_request_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # cola de trabajo (el worker reclama filas en estado queued)
    locked_by: Mapped[str] = mapped_column(String(64), default="")
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)

    analyses: Mapped[list["DeptAnalysis"]] = relationship(back_populates="challenge", cascade="all, delete-orphan")


class DeptAnalysis(Base):
    __tablename__ = "dept_analyses"
    id: Mapped[int] = mapped_column(primary_key=True)
    challenge_id: Mapped[int] = mapped_column(ForeignKey("challenges.id", ondelete="CASCADE"), index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    stage: Mapped[str] = mapped_column(String(30), default="propuestas")
    synthesis: Mapped[str] = mapped_column(Text, default="")
    recommendation: Mapped[str] = mapped_column(Text, default="")
    next_steps: Mapped[list] = mapped_column(JSON, default=list)
    criteria: Mapped[list] = mapped_column(JSON, default=list)
    winner_proposal_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    challenge: Mapped[Challenge] = relationship(back_populates="analyses")
    proposals: Mapped[list["Proposal"]] = relationship(cascade="all, delete-orphan", order_by="Proposal.id")
    debate: Mapped[list["DebateMessage"]] = relationship(cascade="all, delete-orphan", order_by="DebateMessage.id")


class Proposal(Base):
    __tablename__ = "proposals"
    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("dept_analyses.id", ondelete="CASCADE"), index=True)
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    agent_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    title: Mapped[str] = mapped_column(String(200), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    content: Mapped[str] = mapped_column(Text, default="")
    pros: Mapped[list] = mapped_column(JSON, default=list)
    cons: Mapped[list] = mapped_column(JSON, default=list)
    risks: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[int] = mapped_column(Integer, default=50)
    peer_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    moderator_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    final_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    criteria_scores: Mapped[dict] = mapped_column(JSON, default=dict)
    moderator_reason: Mapped[str] = mapped_column(Text, default="")


class DebateMessage(Base):
    __tablename__ = "debate_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("dept_analyses.id", ondelete="CASCADE"), index=True)
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    round: Mapped[int] = mapped_column(Integer, default=1)
    content: Mapped[str] = mapped_column(Text, default="")
    self_critique: Mapped[str] = mapped_column(Text, default="")
    scores: Mapped[list] = mapped_column(JSON, default=list)  # [{proposal_id, score, comment}]
    preferred_proposal_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Conversación: a quién responde y en qué tono (critica | apoyo | pregunta | replica | mezcla)
    reply_to_agent_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kind: Mapped[str] = mapped_column(String(20), default="")
    changed_mind: Mapped[bool] = mapped_column(Boolean, default=False)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    challenge_id: Mapped[int] = mapped_column(ForeignKey("challenges.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    kind: Mapped[str] = mapped_column(String(30))
    department_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    agent_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(Text, default="")


class LLMCall(Base):
    __tablename__ = "llm_calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    challenge_id: Mapped[int | None] = mapped_column(ForeignKey("challenges.id", ondelete="SET NULL"), nullable=True, index=True)
    department_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    agent_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stage: Mapped[str] = mapped_column(String(30))
    model_label: Mapped[str] = mapped_column(String(120))
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


class InterdeptRequest(Base):
    """Solicitud de consulta a otro departamento. La aprueba o rechaza el usuario desde RRHH."""

    __tablename__ = "interdept_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    challenge_id: Mapped[int] = mapped_column(ForeignKey("challenges.id", ondelete="CASCADE"), index=True)
    from_department_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    to_department_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requested_by: Mapped[list] = mapped_column(JSON, default=list)  # ids de agentes
    question: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(10), default="media")
    status: Mapped[str] = mapped_column(String(20), default="pendiente")  # pendiente|aprobada|rechazada
    resulting_challenge_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Deliverable(Base):
    """Entregable de un departamento: la solución ganadora convertida en algo usable.

    Flujo: propuesto (automático, sin coste) → aprobado por ti → generando (worker) → listo | error.
    Nada se genera ni se publica sin tu aprobación. El código va a una rama + Pull Request: fusionarlo es decisión tuya.
    """

    __tablename__ = "deliverables"
    id: Mapped[int] = mapped_column(primary_key=True)
    challenge_id: Mapped[int] = mapped_column(ForeignKey("challenges.id", ondelete="CASCADE"), index=True)
    analysis_id: Mapped[int | None] = mapped_column(ForeignKey("dept_analyses.id", ondelete="CASCADE"), nullable=True)
    department_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    proposal_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    project_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kind: Mapped[str] = mapped_column(String(15), default="informe")  # informe | hoja | codigo
    status: Mapped[str] = mapped_column(String(20), default="propuesto")  # propuesto|aprobado|generando|listo|error|descartado
    title: Mapped[str] = mapped_column(String(250), default="")
    plan: Mapped[str] = mapped_column(Text, default="")  # qué se va a producir (antes de aprobar)
    instructions: Mapped[str] = mapped_column(Text, default="")  # tus indicaciones al aprobar
    summary: Mapped[str] = mapped_column(Text, default="")  # resultado
    content_md: Mapped[str] = mapped_column(Text, default="")  # documento principal en markdown (vista previa)
    preview: Mapped[dict] = mapped_column(JSON, default=dict)  # hojas (tabla) o archivos de código
    files: Mapped[list] = mapped_column(JSON, default=list)  # [{name, size, mime}]
    pr_url: Mapped[str] = mapped_column(String(300), default="")
    branch: Mapped[str] = mapped_column(String(200), default="")
    error: Mapped[str] = mapped_column(Text, default="")
    model_label: Mapped[str] = mapped_column(String(120), default="")
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
