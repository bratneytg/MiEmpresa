"""Catálogo de modelos y plan recomendado por departamento (esfuerzo según importancia y coste).

Precios en USD por millón de tokens (entrada / salida), tarifas estándar de diciembre de 2026.
Revisa los precios en RRHH → Modelos si cambian: se usan para calcular el gasto real.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Agent, Department, HRSettings, ModelConfig

# clave: (nombre visible, proveedor, id del modelo, $ entrada, $ salida, máx. tokens, esfuerzo, nivel)
CATALOG: dict[str, tuple] = {
    "haiku": ("Claude Haiku 5.5", "anthropic", "claude-haiku-5-5", 0.10, 0.50, 1800, "", "economico"),
    "sonnet": ("Claude Sonnet 5.5", "anthropic", "claude-sonnet-5-5", 2.0, 10.0, 2500, "", "potente"),
    "opus": ("Claude Opus 5.5", "anthropic", "claude-opus-5-5", 4.0, 20.0, 2500, "", "potente"),
    "gpt-luna": ("GPT-6 Luna", "openai", "gpt-6-luna", 0.10, 0.50, 3000, "low", "economico"),
    "gpt-terra": ("GPT-6.1 Terra", "openai", "gpt-6.1-terra", 1.0, 5.0, 4000, "low", "equilibrado"),
    "gpt-sol": ("GPT-6.2 Sol", "openai", "gpt-6.2-sol", 2.0, 10.0, 4000, "medium", "potente"),
    "gem-lite": ("Gemini 2.5 Flash-Lite", "google", "gemini-2.5-flash-lite", 0.10, 0.40, 2000, "", "economico"),
    "gem-lite31": ("Gemini 3.1 Flash-Lite", "google", "gemini-3.1-flash-lite", 0.25, 1.50, 3000, "low", "economico"),
    # Gemini 3.8 Flash: 0,75/3,75 hasta el 31-12-2026; se pone ya el precio de 2027 para no quedarse corto.
    "gem-flash": ("Gemini 3.8 Flash", "google", "gemini-3.8-flash", 1.50, 7.50, 4000, "low", "equilibrado"),
    "gem-pro": ("Gemini 3.1 Pro", "google", "gemini-3.1-pro-preview", 2.0, 12.0, 4000, "low", "potente"),
    # DeepSeek: precio de hora punta (fuera de punta es la mitad)
    "ds-flash": ("DeepSeek Flash", "deepseek", "deepseek-flash", 0.30, 1.20, 2500, "", "economico"),
    "ds-pro": ("DeepSeek V4 Pro", "deepseek", "deepseek-v4-pro", 1.32, 3.96, 4000, "", "equilibrado"),
}

# Proveedores distintos dentro de cada departamento: menos "pensamiento único" en el debate.
# El disruptivo usa siempre un proveedor diferente al del analista.
# departamento: (importancia, moderador, analista, estratega, disruptivo, motivo)
PLAN: dict[str, tuple] = {
    "programacion": ("alta", "sonnet", "sonnet", "haiku", "ds-pro",
                     "Errores técnicos caros de arreglar: Claude razona bien sobre código; DeepSeek aporta alternativas."),
    "finanzas": ("alta", "sonnet", "gpt-terra", "haiku", "gem-flash",
                 "Números y escenarios: GPT calcula con rigor; Gemini explora precios poco habituales."),
    "legal": ("alta", "sonnet", "sonnet", "gem-lite31", "gpt-luna",
              "Normativa UE/Alemania: lo más prudente en el analista; los demás, baratos."),
    "seguridad": ("alta", "sonnet", "sonnet", "gpt-luna", "ds-pro",
                  "Un fallo de seguridad es caro: buen analista y un 'atacante' de otro proveedor."),
    "producto": ("media", "haiku", "gem-lite31", "haiku", "gem-flash",
                 "Creatividad de producto con coste moderado."),
    "marketing": ("media", "haiku", "gpt-luna", "haiku", "gem-flash",
                  "Ideas de campaña: modelos baratos y un disruptivo más creativo."),
    "datos": ("media", "haiku", "ds-pro", "haiku", "gem-lite31",
              "Estadística y experimentos: DeepSeek Pro razona bien con números a buen precio."),
    "administracion": ("baja", "haiku", "haiku", "gpt-luna", "ds-flash",
                       "Decisiones del día a día: todo económico."),
    "soporte": ("baja", "haiku", "haiku", "gem-lite", "ds-flash",
                "Respuestas a usuarios y comunidad: todo económico."),
    "innovacion": ("media", "sonnet", None, None, None,
                   "Tres agentes 'locos' de proveedores distintos para que cada uno imagine diferente; un buen moderador filtra."),
}
# Departamentos donde el modelo va por orden de agente y no por arquetipo
PLAN_BY_ORDER: dict[str, list[str]] = {"innovacion": ["gpt-terra", "gem-flash", "sonnet"]}
ROUTER = "haiku"
DEFAULT_AGENT = "haiku"
DEFAULT_MODERATOR = "sonnet"

# Supuestos para estimar el coste de un desafío (tokens por llamada)
EST = {"prop_in": 2500, "prop_out": 1200, "deb_in": 6000, "deb_out": 500, "mod_in": 9000, "mod_out": 1500,
       "router_in": 1500, "router_out": 120}
REASONING_FACTOR = {"": 1.0, "minimal": 1.1, "low": 1.4, "medium": 2.0, "high": 3.0}


def ensure_catalog(db: Session) -> dict[str, ModelConfig]:
    """Crea en RRHH los modelos del catálogo que falten (por proveedor + id) y devuelve el mapa clave → modelo."""
    out: dict[str, ModelConfig] = {}
    for key, (label, provider, name, pin, pout, mtok, effort, tier) in CATALOG.items():
        m = db.scalar(select(ModelConfig).where(ModelConfig.provider == provider, ModelConfig.model_name == name))
        if m is None:
            m = ModelConfig(label=label, provider=provider, model_name=name, price_in=pin, price_out=pout,
                            max_tokens=mtok, reasoning_effort=effort, tier=tier)
            db.add(m)
            db.flush()
        elif not m.tier:
            m.tier = tier
        out[key] = m
    return out


def apply_plan(db: Session) -> dict:
    models = ensure_catalog(db)
    s = db.scalar(select(HRSettings).limit(1))
    s.router_model_id = models[ROUTER].id
    s.default_agent_model_id = models[DEFAULT_AGENT].id
    s.moderator_model_id = models[DEFAULT_MODERATOR].id
    changed = 0
    for d in db.scalars(select(Department)):
        changed += apply_plan_to_department(db, d, models)
    db.commit()
    return {"agents_updated": changed}


def apply_plan_to_department(db: Session, d: Department, models: dict[str, ModelConfig]) -> int:
    plan = PLAN.get(d.slug)
    if not plan:
        return 0
    importance, mod, analyst, strategist, maverick, _ = plan
    d.importance = importance
    d.moderator_model_id = models[mod].id
    changed = 0
    by_order = PLAN_BY_ORDER.get(d.slug)
    for i, a in enumerate(sorted(d.agents, key=lambda x: x.sort_order)):
        if by_order:
            key = by_order[i % len(by_order)]
        else:
            key = {"analista": analyst, "estratega": strategist, "disruptivo": maverick}.get(a.archetype)
        if key:
            a.model_id = models[key].id
            a.api_key_id = None
            changed += 1
    return changed


# Modelos para departamentos nuevos creados desde RRHH: proveedores distintos por agente, según importancia
TEAM_BY_IMPORTANCE = {
    "alta": ["sonnet", "gpt-terra", "ds-pro", "gem-flash", "opus"],
    "media": ["haiku", "gem-flash", "gpt-luna", "ds-pro", "gem-lite31"],
    "baja": ["haiku", "gpt-luna", "gem-lite", "ds-flash", "gem-lite31"],
}
MODERATOR_BY_IMPORTANCE = {"alta": "sonnet", "media": "haiku", "baja": "haiku"}


def team_models(db: Session, importance: str, n: int) -> tuple[list[ModelConfig], ModelConfig]:
    models = ensure_catalog(db)
    keys = TEAM_BY_IMPORTANCE.get(importance, TEAM_BY_IMPORTANCE["media"])
    return [models[keys[i % len(keys)]] for i in range(n)], models[MODERATOR_BY_IMPORTANCE.get(importance, "haiku")]


def plan_preview() -> list[dict]:
    rows = []
    for slug, (importance, mod, analyst, strategist, maverick, why) in PLAN.items():
        if slug in PLAN_BY_ORDER:
            team = [("⚡ Disruptivo", k) for k in PLAN_BY_ORDER[slug]]
        else:
            team = [("Analista", analyst), ("Estratega", strategist), ("⚡ Disruptivo", maverick)]
        rows.append({
            "slug": slug, "importance": importance, "why": why, "moderator": CATALOG[mod][0],
            "agents": [{"role": r, "model": CATALOG[k][0], "provider": CATALOG[k][1]} for r, k in team],
            "providers": sorted({CATALOG[k][1] for _, k in team} | {CATALOG[mod][1]}),
        })
    return rows


def _cost(m: ModelConfig | None, tin: int, tout: int) -> float:
    if m is None:
        return 0.0
    factor = REASONING_FACTOR.get(m.reasoning_effort or "", 1.0)
    return (tin * m.price_in + tout * factor * m.price_out) / 1_000_000


def estimate(db: Session) -> dict:
    """Coste estimado de un desafío en cada departamento con la configuración actual."""
    s = db.scalar(select(HRSettings).limit(1))
    default_agent = db.get(ModelConfig, s.default_agent_model_id) if s.default_agent_model_id else None
    default_mod = db.get(ModelConfig, s.moderator_model_id) if s.moderator_model_id else default_agent
    router = db.get(ModelConfig, s.router_model_id) if s.router_model_id else default_agent
    rounds = s.debate_rounds
    out = []
    for d in db.scalars(select(Department).order_by(Department.sort_order)):
        agents = [a for a in d.agents if a.active]
        total = 0.0
        for a in agents:
            m = db.get(ModelConfig, a.model_id) if a.model_id else default_agent
            total += _cost(m, EST["prop_in"], EST["prop_out"])
            if len(agents) > 1:
                total += rounds * _cost(m, EST["deb_in"], EST["deb_out"])
        mod = db.get(ModelConfig, d.moderator_model_id) if d.moderator_model_id else default_mod
        total += _cost(mod, EST["mod_in"], EST["mod_out"])
        out.append({"department_id": d.id, "cost": round(total, 4)})
    return {"router": round(_cost(router, EST["router_in"], EST["router_out"]), 5), "departments": out}
