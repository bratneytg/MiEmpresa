"""Motor de análisis: enrutado → propuestas → debate → moderación → solicitudes interdepartamentales.

Se ejecuta siempre en el worker (segundo plano), nunca en la petición HTTP.
Ningún agente tiene herramientas de acción: solo razonan y proponen.
"""
from __future__ import annotations

import asyncio
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select, update

from . import deliverables, simulation
from .db import session_scope
from .llm import PROVIDERS, LLMError, ModelSpec, complete, extract_json
from .models import (
    Agent,
    ApiKey,
    Challenge,
    DebateMessage,
    Department,
    DeptAnalysis,
    Event,
    HRSettings,
    InterdeptRequest,
    LLMCall,
    ModelConfig,
    Project,
    Proposal,
)
from .security import decrypt_secret

# Mínimo de tokens de respuesta por etapa (una propuesta en markdown + JSON ocupa bastante)
MIN_TOKENS = {"enrutado": 400, "propuesta": 3500, "debate": 1800, "moderacion": 3000}
CRITERIA = ["viabilidad", "coste", "impacto", "riesgo", "originalidad"]
PEER_WEIGHT = 0.5  # peso de la votación entre agentes frente a la nota del moderador


class EngineError(Exception):
    pass


@dataclass
class AgentCtx:
    id: int
    name: str
    role_title: str
    archetype: str
    profile: str
    is_maverick: bool
    temperature: float
    avatar_seed: str
    spec: ModelSpec
    key: str | None

    def snapshot(self) -> dict:
        return {"id": self.id, "name": self.name, "role_title": self.role_title, "archetype": self.archetype,
                "is_maverick": self.is_maverick, "avatar_seed": self.avatar_seed, "model": self.spec.label}


@dataclass
class DeptCtx:
    id: int
    slug: str
    name: str
    mission: str
    agents: list[AgentCtx]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum() or ch == " ").strip()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Run:
    def __init__(self, challenge_id: int):
        self.cid = challenge_id
        self.lock = asyncio.Lock()

    # ------------------------------------------------------------ utilidades
    def event(self, kind: str, message: str, department_id: int | None = None, agent_id: int | None = None) -> None:
        with session_scope() as db:
            db.add(Event(challenge_id=self.cid, kind=kind, message=message,
                         department_id=department_id, agent_id=agent_id))

    def set_challenge(self, **fields) -> None:
        with session_scope() as db:
            db.execute(update(Challenge).where(Challenge.id == self.cid).values(**fields))

    def bump_progress(self, amount: float) -> None:
        with session_scope() as db:
            c = db.get(Challenge, self.cid)
            c.progress = min(0.99, (c.progress or 0) + amount)

    def _spec(self, m: ModelConfig | None) -> ModelSpec:
        if self.simulation or m is None:
            return ModelSpec("simulacion", "simulacion", "", 1500, 0, 0, "Simulación")
        return ModelSpec(m.provider, m.model_name, m.base_url or "", m.max_tokens, m.price_in, m.price_out, m.label,
                         m.reasoning_effort or "")

    def _resolve(self, db, m: ModelConfig | None, explicit_key_id: int | None, fallback: ModelConfig | None,
                 who: str) -> tuple[ModelSpec, str | None]:
        """Modelo + clave. Si falta la clave de ese proveedor, se usa el modelo por defecto y se avisa."""
        spec, key = self._spec(m), self._key_for(db, m, explicit_key_id)
        needs_key = m is not None and not self.simulation and m.provider not in ("simulacion", "openai_compatible")
        if needs_key and not key and fallback is not None and fallback.id != m.id:
            fkey = self._key_for(db, fallback, None)
            if fkey or fallback.provider == "simulacion":
                self.notes.append((getattr(self, "_cur_dept", None), f"{who}: sin clave de {PROVIDERS.get(m.provider, {}).get('label', m.provider)}, "
                                  f"usa {fallback.label}"))
                return self._spec(fallback), fkey
        return spec, key

    def _key_for(self, db, m: ModelConfig | None, explicit_key_id: int | None) -> str | None:
        if self.simulation or m is None or m.provider == "simulacion":
            return None
        for kid in (explicit_key_id, m.default_key_id):
            if kid:
                k = db.get(ApiKey, kid)
                if k:
                    return decrypt_secret(k.encrypted_value)
        k = db.scalar(select(ApiKey).where(ApiKey.provider == m.provider).order_by(ApiKey.id))
        if k is None and m.provider == "openai_compatible":
            return None
        return decrypt_secret(k.encrypted_value) if k else None

    async def call(self, *, stage: str, spec: ModelSpec, key: str | None, system: str, user: str,
                   temperature: float | None, simulate, department_id=None, agent_id=None) -> dict:
        """Llama al modelo, contabiliza coste y devuelve el JSON. Reintenta una vez si el JSON es inválido."""
        last_error: Exception | None = None
        max_tokens = max(spec.max_tokens or 0, MIN_TOKENS.get(stage, 1500))
        for attempt in range(2):
            prompt = user
            if attempt == 1:
                prompt += ("\n\nIMPORTANTE: tu respuesta anterior se cortó por larga. Sé más breve (máx. 300 palabras en "
                           "los textos) y responde SOLO con el objeto JSON completo." if truncated else
                           "\n\nIMPORTANTE: tu respuesta anterior no era JSON válido. Responde SOLO con el objeto JSON.")
            ok = True
            try:
                res = await complete(spec, key, system, prompt, temperature=temperature, simulate=simulate,
                                     max_tokens=max_tokens)
            except LLMError:
                self._record(stage, spec, 0, 0, department_id, agent_id, ok=False)
                raise
            cost = spec.cost(res.tokens_in, res.tokens_out)
            truncated = res.truncated
            try:
                data = extract_json(res.text)
            except (ValueError, Exception) as exc:  # noqa: BLE001
                ok, last_error = False, exc
                data = None
            self._record(stage, spec, res.tokens_in, res.tokens_out, department_id, agent_id, ok=ok, cost=cost)
            if data is not None:
                return data
            if truncated:
                max_tokens = min(max_tokens * 2, 8000)
        raise EngineError(f"Respuesta no válida del modelo ({last_error})")

    def _record(self, stage, spec, tin, tout, department_id, agent_id, ok=True, cost=0.0):
        with session_scope() as db:
            db.add(LLMCall(challenge_id=self.cid, department_id=department_id, agent_id=agent_id, stage=stage,
                           model_label=spec.label, tokens_in=tin, tokens_out=tout, cost_usd=cost, ok=ok))
            db.execute(update(Challenge).where(Challenge.id == self.cid).values(
                tokens_in=Challenge.tokens_in + tin, tokens_out=Challenge.tokens_out + tout,
                cost_usd=Challenge.cost_usd + cost))

    # ------------------------------------------------------------- carga
    def load(self) -> None:
        with session_scope() as db:
            c = db.get(Challenge, self.cid)
            if c is None:
                raise EngineError("Desafío no encontrado")
            self.simulation = bool(c.simulation)
            self.title, self.prompt, self.context = c.title, c.prompt, c.context or ""
            self.forced = list(c.forced_department_ids or [])
            s = db.scalar(select(HRSettings).limit(1))
            if s is None:
                raise EngineError("Faltan los ajustes de RRHH")
            self.settings = {
                "debate_rounds": max(0, min(3, s.debate_rounds)),
                "parallel": s.parallel_proposals is not False,
                "max_departments": max(1, s.max_departments),
                "company_context": s.company_context,
                "language": s.language or "español",
                "budget": s.monthly_budget_usd,
            }
            default_model = db.get(ModelConfig, s.default_agent_model_id) if s.default_agent_model_id else None
            router_m = db.get(ModelConfig, s.router_model_id) if s.router_model_id else default_model
            moder_m = db.get(ModelConfig, s.moderator_model_id) if s.moderator_model_id else default_model
            self.notes: list[str] = []
            self.router = self._resolve(db, router_m, None, default_model, "Dirección")
            self.moderator = self._resolve(db, moder_m, None, default_model, "Moderador")
            self.dept_moderators: dict[int, tuple] = {}

            projects = db.scalars(select(Project).where(Project.id.in_(c.project_ids or []))).all()
            self.projects_txt = "\n".join(f"- {p.name} ({p.stage}): {p.description}" for p in projects)
            # Ficha de cada proyecto (leída de GitHub o del servidor): va en el prompt de sistema, que se cachea.
            fichas = []
            for p in projects:
                if p.knowledge:
                    fichas.append(f"### Proyecto {p.name}\n{p.knowledge[:7000]}")
            self.projects_knowledge = "\n\n".join(fichas)

            self.departments: list[DeptCtx] = []
            for d in db.scalars(select(Department).where(Department.active.is_(True)).order_by(Department.sort_order)):
                self._cur_dept = d.id
                agents = []
                for a in d.agents:
                    if not a.active:
                        continue
                    m = db.get(ModelConfig, a.model_id) if a.model_id else default_model
                    if m is not None and not m.active:
                        m = default_model
                    spec, key = self._resolve(db, m, a.api_key_id, default_model, f"{a.name} ({d.name})")
                    agents.append(AgentCtx(a.id, a.name, a.role_title, a.archetype, a.profile, a.is_maverick,
                                           a.temperature, a.avatar_seed, spec, key))
                if agents:
                    self.departments.append(DeptCtx(d.id, d.slug, d.name, d.mission, agents))
                    if d.moderator_model_id:
                        dm = db.get(ModelConfig, d.moderator_model_id)
                        if dm is not None and dm.active:
                            self.dept_moderators[d.id] = self._resolve(db, dm, None, default_model, f"Moderador de {d.name}")

            if not self.simulation and self.settings["budget"] > 0:
                start = _utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                spent = db.scalar(select(func.coalesce(func.sum(LLMCall.cost_usd), 0)).where(LLMCall.created_at >= start))
                if spent >= self.settings["budget"]:
                    raise EngineError(f"Presupuesto mensual alcanzado ({spent:.2f} $ de {self.settings['budget']:.2f} $). "
                                      "Puedes subirlo en RRHH → Ajustes.")
        if not self.departments:
            raise EngineError("No hay departamentos activos con agentes")

    # --------------------------------------------------------- prompts base
    def dept_list_txt(self) -> str:
        return "\n".join(f"- {d.slug}: {d.name} — {d.mission}" for d in self.departments)

    def challenge_txt(self) -> str:
        parts = [f"DESAFÍO: {self.title}", self.prompt]
        if self.context:
            parts.append(f"CONTEXTO ADICIONAL:\n{self.context}")
        if self.projects_txt:
            parts.append(f"PROYECTOS AFECTADOS:\n{self.projects_txt}")
        return "\n\n".join(parts)

    def agent_system(self, dept: DeptCtx, a: AgentCtx) -> str:
        return f"""{self.settings['company_context']}

Eres {a.name}, {a.role_title} del departamento de {dept.name} de MiEmpresa.
Misión del departamento: {dept.mission}
Tu perfil: {a.profile}

Reglas obligatorias:
- Respondes SOLO desde la perspectiva de {dept.name}. No resuelvas cuestiones de otros departamentos.
- Si tu análisis depende de algo de otro departamento, no lo respondas tú: créalo como solicitud en "solicitudes", indicando el departamento y la pregunta concreta. El fundador decidirá si se consulta.
- Sin sesgo de confirmación: busca activamente argumentos en contra de tu propia idea, cuestiona las premisas del enunciado y no des la razón a nadie por defecto.
- Sé concreto: cifras orientativas, pasos, ejemplos. Nada de generalidades.
- Todo es consultivo: no se ejecuta nada.
- Idioma: {self.settings['language']}.
- Responde ÚNICAMENTE con un objeto JSON válido, sin texto adicional.

Departamentos existentes (para las solicitudes):
{self.dept_list_txt()}""" + (f"""

FICHAS DE LOS PROYECTOS IMPLICADOS (generadas leyendo su código; úsalas como hechos sobre el proyecto):
{self.projects_knowledge}""" if self.projects_knowledge else "")

    # --------------------------------------------------------------- etapas
    async def route(self) -> list[DeptCtx]:
        by_id = {d.id: d for d in self.departments}
        if self.forced:
            chosen = [by_id[i] for i in self.forced if i in by_id]
            if chosen:
                self.set_challenge(selected_department_ids=[d.id for d in chosen],
                                   router_reason="Departamentos elegidos manualmente.")
                self.event("enrutado", "Departamentos elegidos manualmente: " + ", ".join(d.name for d in chosen))
                return chosen
        maxd = self.settings["max_departments"]
        spec, key = self.router
        system = (f"{self.settings['company_context']}\n\nEres el director de MiEmpresa y solo decides qué departamentos "
                  "deben analizar un desafío. Elige el MÍNIMO estrictamente necesario: normalmente uno. Añade otro solo si "
                  "el desafío no puede responderse sin él. Las dependencias secundarias NO justifican añadir un "
                  "departamento: ya se gestionarán como solicitudes.\nResponde solo con JSON.")
        user = (f"{self.challenge_txt()}\n\nDepartamentos disponibles:\n{self.dept_list_txt()}\n\n"
                f"Máximo {maxd} departamento(s). Devuelve: "
                '{"departamentos": ["slug"], "motivo": "una o dos frases"}')
        data = await self.call(stage="enrutado", spec=spec, key=key, system=system, user=user, temperature=0.0,
                               simulate=lambda: simulation.route(self.title + " " + self.prompt, self.departments, maxd))
        slugs = data.get("departamentos") or []
        chosen = []
        for s in slugs:
            d = self.find_dept(str(s))
            if d and d not in chosen:
                chosen.append(d)
        if not chosen:
            chosen = [simulation.best_dept(self.title + " " + self.prompt, self.departments)]
        chosen = chosen[:maxd]
        reason = str(data.get("motivo", ""))[:1000]
        self.set_challenge(selected_department_ids=[d.id for d in chosen], router_reason=reason)
        self.event("enrutado", f"El director asigna: {', '.join(d.name for d in chosen)}. {reason}")
        return chosen

    def find_dept(self, ref: str) -> DeptCtx | None:
        r = _norm(ref)
        for d in self.departments:
            if r in (_norm(d.slug), _norm(d.name)):
                return d
        for d in self.departments:
            if r and (r in _norm(d.name) or _norm(d.slug) in r):
                return d
        return None

    async def run_department(self, dept: DeptCtx, analysis_id: int, share: float) -> None:
        n = len(dept.agents)
        rounds = self.settings["debate_rounds"]
        steps = n + n * rounds + 1
        step = share / steps

        # 1) Propuestas. En paralelo (por defecto): los agentes piensan a la vez, cada uno desde su enfoque y sabiendo
        #    qué enfoques tienen sus compañeros para no solaparse. En cadena: cada uno ve lo ya propuesto (más lento).
        schema = ("Devuelve exactamente este JSON:\n"
                  '{"titulo": "nombre corto del camino", "resumen": "2-3 frases", '
                  '"propuesta": "explicación en markdown con pasos y cifras (máx. 350 palabras)", '
                  '"pros": ["..."], "contras": ["..."], "riesgos": ["..."], "confianza": 0-100, '
                  '"solicitudes": [{"departamento": "slug", "pregunta": "...", "motivo": "...", "prioridad": "alta|media|baja"}]}')
        results: dict[int, tuple[int, dict]] = {}

        async def propose(a: AgentCtx, prev: str) -> None:
            if prev:
                guide = f"Caminos ya propuestos por tus compañeros (NO los repitas; propone un camino claramente distinto):\n{prev}\n\n"
            else:
                mates = "\n".join(f"- {x.name} ({x.role_title}{', disruptivo' if x.is_maverick else ''}): {x.profile[-220:]}"
                                   for x in dept.agents if x.id != a.id)
                guide = ("Tus compañeros están pensando a la vez que tú, cada uno desde su enfoque:\n" + mates +
                         "\n\nPropón un camino que salga de TU enfoque y que no sea el que ellos propondrían. "
                         "Evita la opción obvia si encaja mejor con otro perfil.\n\n") if mates else ""
            user = f"{self.challenge_txt()}\n\n{guide}Propón TU camino para resolver el desafío. {schema}"
            try:
                data = await self.call(stage="propuesta", spec=a.spec, key=a.key, system=self.agent_system(dept, a),
                                       user=user, temperature=a.temperature, department_id=dept.id, agent_id=a.id,
                                       simulate=lambda: simulation.proposal(self.title, dept, a))
            except (LLMError, EngineError) as exc:
                self.event("error", f"{a.name} no pudo proponer: {exc}", dept.id, a.id)
                self.bump_progress(step)
                if isinstance(exc, LLMError) and "API key" in str(exc):
                    raise
                return
            with session_scope() as db:
                p = Proposal(analysis_id=analysis_id, agent_id=a.id, agent_snapshot=a.snapshot(),
                             title=str(data.get("titulo", "Propuesta"))[:200], summary=str(data.get("resumen", "")),
                             content=str(data.get("propuesta", "")), pros=_strlist(data.get("pros")),
                             cons=_strlist(data.get("contras")), risks=_strlist(data.get("riesgos")),
                             confidence=_clamp_int(data.get("confianza"), 0, 100, 50))
                db.add(p)
                db.flush()
                results[a.id] = (p.id, data)
            self.event("propuesta", f"{a.name} propone «{data.get('titulo', 'Propuesta')}»", dept.id, a.id)
            self.bump_progress(step)

        if self.settings["parallel"]:
            for a in dept.agents:
                self.event("pensando", f"{a.name} está preparando su propuesta…", dept.id, a.id)
            outcome = await asyncio.gather(*(propose(a, "") for a in dept.agents), return_exceptions=True)
            fatal = next((e for e in outcome if isinstance(e, Exception)), None)
            if fatal and not results:
                raise fatal
        else:
            for a in dept.agents:
                self.event("pensando", f"{a.name} está preparando su propuesta…", dept.id, a.id)
                prev = "\n".join(f"- {x.name}: {results[x.id][1].get('titulo', '')} — {results[x.id][1].get('resumen', '')}"
                                 for x in dept.agents if x.id in results)
                await propose(a, prev)
        # Orden estable (el de la plantilla) aunque terminen en otro orden
        proposals: list[tuple[AgentCtx, int, dict]] = [(a, *results[a.id]) for a in dept.agents if a.id in results]

        if not proposals:
            raise EngineError(f"Ningún agente de {dept.name} pudo proponer")

        labels = {pid: f"P{i + 1}" for i, (_, pid, _) in enumerate(proposals)}
        by_label = {v: k for k, v in labels.items()}
        proposals_txt = "\n\n".join(
            f"### {labels[pid]} — {a.name} ({a.role_title}{', perfil disruptivo' if a.is_maverick else ''}): {d.get('titulo', '')}\n"
            f"Resumen: {d.get('resumen', '')}\n{str(d.get('propuesta', ''))[:2500]}\n"
            f"Pros: {'; '.join(_strlist(d.get('pros')))}\nContras: {'; '.join(_strlist(d.get('contras')))}"
            for a, pid, d in proposals)

        # 2) Debate: una conversación por turnos. Cada agente lee lo que han dicho los anteriores, les responde
        #    por su nombre (rebate, pregunta, apoya o propone mezclar) y puntúa las propuestas de los demás.
        self.set_analysis(analysis_id, stage="debate")
        debate_log: list[str] = []
        latest_scores: dict[tuple[int, int], float] = {}  # (agente, propuesta) → última nota que le puso
        names = {a.name.lower(): a.id for a, _, _ in proposals}
        if len(proposals) > 1:
            for r in range(1, rounds + 1):
                self.event("debate", f"Ronda de debate {r} en {dept.name}", dept.id)
                for turn, (a, own_pid, _) in enumerate(proposals):
                    self.event("pensando", f"{a.name} está escribiendo en el debate…", dept.id, a.id)
                    others = [labels[pid] for _, pid, _ in proposals if pid != own_pid]
                    mates = [x.name for x, _, _ in proposals if x.id != a.id]
                    transcript = "\n".join(debate_log) if debate_log else "(nadie ha hablado todavía: abres tú el debate)"
                    user = (f"{self.challenge_txt()}\n\nPROPUESTAS DEL DEPARTAMENTO:\n{proposals_txt}\n\n"
                            f"CONVERSACIÓN HASTA AHORA:\n{transcript}\n\n"
                            f"Eres {a.name} y tu propuesta es {labels[own_pid]}. Es tu turno en la ronda {r}. Habla como en una "
                            f"reunión real con {', '.join(mates)}: dirígete a alguien por su nombre, responde a lo que ha dicho "
                            "(rebate con argumentos, pregunta lo que no esté claro, reconoce cuando tenga razón o propone "
                            "combinar ideas). Sin sesgo de confirmación: si te han convencido, dilo y cambia de opinión. "
                            f"Puntúa de 1 a 10 las propuestas {', '.join(others)} con un comentario concreto para cada una. Devuelve:\n"
                            '{"mensaje": "tu intervención (4-8 frases, en primera persona, dirigida a tus compañeros)", '
                            '"responde_a": "nombre del compañero al que contestas", '
                            '"tipo": "critica|apoyo|pregunta|replica|mezcla", '
                            '"criticas": [{"propuesta": "P2", "puntuacion": 1-10, "comentario": "..."}], '
                            '"autocritica": "punto débil de tu propia propuesta", "preferida": "P1", '
                            '"cambia_de_opinion": true/false}')
                    try:
                        data = await self.call(stage="debate", spec=a.spec, key=a.key, system=self.agent_system(dept, a),
                                               user=user, temperature=a.temperature, department_id=dept.id, agent_id=a.id,
                                               simulate=lambda a=a, own_pid=own_pid, turn=turn: simulation.debate(
                                                   a, own_pid, labels, proposals, turn, r))
                    except (LLMError, EngineError) as exc:
                        self.event("error", f"{a.name} no pudo debatir: {exc}", dept.id, a.id)
                        self.bump_progress(step)
                        continue
                    self.bump_progress(step)
                    scores = []
                    for c in data.get("criticas") or []:
                        pid = by_label.get(str(c.get("propuesta", "")).strip().upper())
                        if pid is None or pid == own_pid:
                            continue
                        sc = _clamp_float(c.get("puntuacion"), 1, 10, 5)
                        latest_scores[(a.id, pid)] = sc
                        scores.append({"proposal_id": pid, "score": sc, "comment": str(c.get("comentario", ""))})
                    pref = by_label.get(str(data.get("preferida", "")).strip().upper())
                    msg = str(data.get("mensaje", ""))
                    reply_to = names.get(str(data.get("responde_a", "")).strip().lower())
                    kind = str(data.get("tipo", "")).strip().lower()
                    kind = kind if kind in ("critica", "apoyo", "pregunta", "replica", "mezcla") else ""
                    changed = bool(data.get("cambia_de_opinion")) and data.get("cambia_de_opinion") not in ("false", "no")
                    with session_scope() as db:
                        db.add(DebateMessage(analysis_id=analysis_id, agent_id=a.id, round=r, content=msg,
                                             self_critique=str(data.get("autocritica", "")), scores=scores,
                                             preferred_proposal_id=pref, reply_to_agent_id=reply_to if reply_to != a.id else None,
                                             kind=kind, changed_mind=changed))
                    notas = ", ".join(f"{labels[x['proposal_id']]}={x['score']:g}" for x in scores)
                    debate_log.append(f"[{a.name}, ronda {r}] {msg} (notas: {notas}; prefiere {labels.get(pref, '?')})")
                    self.event("debate", f"{a.name}: {msg[:180]}", dept.id, a.id)
        else:
            for _ in range(rounds * n):
                self.bump_progress(step)
        peer_scores: dict[int, list[float]] = {pid: [] for _, pid, _ in proposals}
        for (_, pid), sc in latest_scores.items():
            peer_scores[pid].append(sc)

        # 3) Moderación: un moderador neutral puntúa con criterios y sintetiza.
        self.set_analysis(analysis_id, stage="evaluacion")
        self.event("evaluacion", f"El moderador de {dept.name} evalúa los caminos", dept.id)
        spec, key = self.dept_moderators.get(dept.id, self.moderator)
        system = (f"{self.settings['company_context']}\n\nEres el moderador neutral del departamento de {dept.name}. "
                  "Evalúas las propuestas y el debate sin sesgo de confirmación: no favoreces la opción convencional por "
                  "defecto ni la original por ser original. Juzgas desde la perspectiva de este departamento únicamente. "
                  f"Idioma: {self.settings['language']}. Responde solo con JSON.")
        user = (f"{self.challenge_txt()}\n\nPROPUESTAS:\n{proposals_txt}\n\nDEBATE:\n" + ("\n".join(debate_log) or "(sin debate)")
                + "\n\nPuntúa cada propuesta de 0 a 10 en total y de 0 a 10 en cada criterio "
                "(en 'coste' y 'riesgo', 10 = coste o riesgo MUY BAJO). Devuelve:\n"
                '{"ranking": [{"propuesta": "P1", "puntuacion": 0-10, "razon": "...", '
                '"criterios": {"viabilidad": 0-10, "coste": 0-10, "impacto": 0-10, "riesgo": 0-10, "originalidad": 0-10}}], '
                '"sintesis": "comparación de los caminos (markdown)", "recomendacion": "qué camino o combinación recomiendas y por qué", '
                '"proximos_pasos": ["..."]}')
        try:
            mod = await self.call(stage="moderacion", spec=spec, key=key, system=system, user=user, temperature=0.2,
                                  department_id=dept.id, simulate=lambda: simulation.moderation(labels, proposals, peer_scores))
        except (LLMError, EngineError) as exc:
            self.event("error", f"El moderador no pudo evaluar: {exc}. Se usa solo la votación entre agentes.", dept.id)
            mod = {"ranking": [], "sintesis": "", "recomendacion": "", "proximos_pasos": []}

        mod_scores: dict[int, dict] = {}
        for item in mod.get("ranking") or []:
            pid = by_label.get(str(item.get("propuesta", "")).strip().upper())
            if pid:
                mod_scores[pid] = item
        final: list[tuple[float, int]] = []
        with session_scope() as db:
            for _, pid, _ in proposals:
                p = db.get(Proposal, pid)
                peers = peer_scores.get(pid) or []
                p.peer_score = round(sum(peers) / len(peers), 2) if peers else None
                item = mod_scores.get(pid)
                if item:
                    p.moderator_score = _clamp_float(item.get("puntuacion"), 0, 10, 5)
                    p.moderator_reason = str(item.get("razon", ""))
                    crit = item.get("criterios") or {}
                    p.criteria_scores = {k: _clamp_float(crit.get(k), 0, 10, 5) for k in CRITERIA}
                parts = [(p.peer_score, PEER_WEIGHT), (p.moderator_score, 1 - PEER_WEIGHT)]
                parts = [(v, w) for v, w in parts if v is not None]
                p.final_score = round(sum(v * w for v, w in parts) / sum(w for _, w in parts), 2) if parts else p.confidence / 10
                final.append((p.final_score, pid))
            final.sort(reverse=True)
            for rank, (_, pid) in enumerate(final, start=1):
                db.get(Proposal, pid).rank = rank
            an = db.get(DeptAnalysis, analysis_id)
            an.synthesis = str(mod.get("sintesis", ""))
            an.recommendation = str(mod.get("recomendacion", ""))
            an.next_steps = _strlist(mod.get("proximos_pasos"))
            an.criteria = CRITERIA
            an.winner_proposal_id = final[0][1] if final else None
            an.status, an.stage = "done", "terminado"
        self.bump_progress(step)
        winner = next(d for _, pid, d in proposals if pid == final[0][1])
        self.event("ganador", f"Camino mejor valorado en {dept.name}: «{winner.get('titulo', '')}»", dept.id)

        # 4) Solicitudes a otros departamentos (no se ejecutan: el fundador decide en RRHH).
        self.create_requests(dept, proposals)
        # 5) Entregable propuesto (sin coste): espera tu aprobación para generarse.
        deliverables.propose(self.cid, analysis_id)

    def create_requests(self, dept: DeptCtx, proposals) -> None:
        involved = set(self._selected)
        merged: dict[int, dict] = {}
        for a, _, data in proposals:
            for s in data.get("solicitudes") or []:
                if not isinstance(s, dict):
                    continue
                target = self.find_dept(str(s.get("departamento", "")))
                question = str(s.get("pregunta", "")).strip()
                if not target or target.id == dept.id or target.id in involved or not question:
                    continue
                m = merged.setdefault(target.id, {"questions": [], "reasons": [], "agents": [], "priority": "baja"})
                m["questions"].append(question)
                if s.get("motivo"):
                    m["reasons"].append(str(s["motivo"]))
                m["agents"].append(a.id)
                pr = str(s.get("prioridad", "media")).lower()
                if _prio(pr) > _prio(m["priority"]):
                    m["priority"] = pr if pr in ("alta", "media", "baja") else "media"
        with session_scope() as db:
            for tid, m in merged.items():
                db.add(InterdeptRequest(
                    challenge_id=self.cid, from_department_id=dept.id, to_department_id=tid,
                    requested_by=sorted(set(m["agents"])), priority=m["priority"],
                    question="\n".join(f"• {q}" for q in dict.fromkeys(m["questions"])),
                    reason="\n".join(dict.fromkeys(m["reasons"])),
                ))
        for tid in merged:
            t = next(d for d in self.departments if d.id == tid)
            self.event("solicitud", f"{dept.name} solicita consultar a {t.name} (pendiente de tu aprobación)", dept.id)

    def set_analysis(self, analysis_id: int, **fields) -> None:
        with session_scope() as db:
            db.execute(update(DeptAnalysis).where(DeptAnalysis.id == analysis_id).values(**fields))

    # ----------------------------------------------------------------- run
    async def execute(self) -> None:
        self.load()
        self.set_challenge(status="running", stage="enrutado", progress=0.02, started_at=_utcnow(), error="")
        self.event("inicio", "Desafío recibido por la dirección" + (" (modo simulación)" if self.simulation else ""))
        chosen = await self.route()
        self._selected = [d.id for d in chosen]
        for dep, note in dict.fromkeys(self.notes):
            if dep is None or dep in self._selected:
                self.event("aviso", note, dep)
        self.set_challenge(stage="propuestas", progress=0.08)
        analyses = []
        with session_scope() as db:
            for d in chosen:
                an = DeptAnalysis(challenge_id=self.cid, department_id=d.id, status="running", stage="propuestas")
                db.add(an)
                db.flush()
                analyses.append((d, an.id))
        share = 0.9 / len(chosen)
        results = await asyncio.gather(*(self.run_department(d, aid, share) for d, aid in analyses),
                                       return_exceptions=True)
        errors = [r for r in results if isinstance(r, Exception)]
        for (d, aid), r in zip(analyses, results):
            if isinstance(r, Exception):
                self.set_analysis(aid, status="error", stage="error", synthesis=str(r))
        if errors and len(errors) == len(results):
            raise errors[0]
        self.set_challenge(status="done", stage="terminado", progress=1.0, finished_at=_utcnow())
        self.event("fin", "Informe listo")


async def run_challenge(challenge_id: int) -> None:
    run = Run(challenge_id)
    try:
        await run.execute()
    except Exception as exc:  # noqa: BLE001 - se registra en el desafío
        run.set_challenge(status="error", stage="error", error=str(exc)[:2000], finished_at=_utcnow())
        run.event("error", f"El análisis se detuvo: {exc}")


# ------------------------------------------------------------------ helpers
def _strlist(v) -> list[str]:
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()][:12]
    if isinstance(v, str) and v.strip():
        return [v.strip()]
    return []


def _clamp_int(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(round(float(v)))))
    except (TypeError, ValueError):
        return default


def _clamp_float(v, lo, hi, default):
    try:
        return max(lo, min(hi, round(float(v), 2)))
    except (TypeError, ValueError):
        return default


def _prio(p: str) -> int:
    return {"baja": 0, "media": 1, "alta": 2}.get(p, 1)

