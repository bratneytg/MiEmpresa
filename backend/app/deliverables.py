"""Entregables: convierten la solución ganadora de un departamento en algo usable, con tu aprobación.

  informe → documento Word (.docx) + markdown          (Legal, Seguridad, Producto, Administración…)
  hoja    → Excel (.xlsx) con fórmulas + informe        (Finanzas, Datos, Marketing…)
  codigo  → cambios en el repo: rama + Pull Request en GitHub, y .zip con los archivos  (Programación)

Nada se genera sin aprobar y nada se fusiona en tu código: el Pull Request lo revisas y lo aceptas tú en GitHub.
"""
from __future__ import annotations

import base64
import io
import json
import re
import shutil
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import jwt
from sqlalchemy import select, update

from . import config
from .db import session_scope
from .llm import LLMError, ModelSpec, complete, extract_json
from .models import (
    ApiKey,
    Challenge,
    Department,
    DeptAnalysis,
    Deliverable,
    HRSettings,
    LLMCall,
    ModelConfig,
    Project,
    Proposal,
)
from .projects_sync import GH, _gh_headers, _is_secret, github_token
from .security import decrypt_secret

FILES_DIR = config.DATA_DIR / "entregables"
KINDS = {"informe": "Informe (Word)", "hoja": "Hoja de cálculo (Excel)", "codigo": "Código (Pull Request)"}
MAX_CODE_FILES = 10
MAX_READ_CHARS = 40000

DEFAULT_KIND = {
    "programacion": "codigo", "finanzas": "hoja", "datos": "hoja", "marketing": "hoja",
    "legal": "informe", "seguridad": "informe", "producto": "informe", "administracion": "informe",
    "soporte": "informe", "innovacion": "informe",
}

# Qué tiene que contener el entregable de cada departamento
GUIDES = {
    "programacion": "Implementa la solución en el código del proyecto: cambios mínimos, limpios y coherentes con el estilo "
                    "existente, con pruebas si el proyecto las tiene y pasos para comprobarlo.",
    "legal": "Informe legal: resumen ejecutivo, normativa aplicable (UE/Alemania: RGPD, DSA, ley de consumo, fiscalidad básica, "
             "políticas de Google Play/App Store si aplica), análisis de riesgos con su gravedad, obligaciones concretas, "
             "borradores de textos necesarios (cláusulas, avisos, política de privacidad o términos) y próximos pasos. "
             "Añade al final que no sustituye el asesoramiento de un abogado colegiado.",
    "finanzas": "Modelo financiero en hojas: supuestos editables, escenarios (pesimista, base, optimista) con fórmulas que "
                "dependan de los supuestos, proyección mensual de 12 meses (usuarios, ingresos, costes, beneficio) y punto de "
                "equilibrio. Informe con la recomendación y cómo usar el modelo.",
    "datos": "Plan de datos en hojas: catálogo de métricas/KPI (definición, fórmula, fuente, frecuencia, objetivo), plan de "
             "eventos a registrar y diseño de experimentos (hipótesis, métrica, tamaño de muestra, duración). Informe explicativo.",
    "marketing": "Plan de marketing ejecutable en hojas: calendario de contenidos de 4 semanas (fecha, canal, formato, texto "
                 "listo para publicar, hashtags, objetivo) y presupuesto/KPI por canal. Informe con la estrategia.",
    "seguridad": "Informe de seguridad: resumen ejecutivo, amenazas y vulnerabilidades priorizadas (gravedad, probabilidad), "
                 "medidas concretas paso a paso (comandos/configuración cuando aplique), checklist de verificación y plan de "
                 "respuesta a incidentes.",
    "producto": "Documento de producto (PRD): problema, usuarios objetivo, objetivos y métricas, alcance (sí/no), "
                "historias de usuario con criterios de aceptación, flujo de pantallas descrito, riesgos y plan de lanzamiento.",
    "administracion": "Procedimiento operativo: objetivo, responsables, pasos numerados, herramientas, plantillas y checklist, "
                      "calendario de revisión.",
    "soporte": "Kit de soporte: FAQ lista para publicar, plantillas de respuesta para los casos más comunes, guía de tono, "
               "flujo de escalado y métricas de satisfacción.",
    "innovacion": "Dossier de concepto: la idea en una frase, problema y oportunidad, cómo funciona, por qué ahora, "
                  "experimento barato para validarla en 2 semanas (hipótesis, métrica, coste), riesgos y siguientes pasos.",
}
GENERIC_GUIDE = "Documento práctico y listo para usar que lleve a cabo la solución ganadora: pasos, responsables, plazos y checklist."


def kind_for(dept: Department | None) -> str:
    if dept is None:
        return "informe"
    return dept.deliverable_kind or DEFAULT_KIND.get(dept.slug, "informe")


# ---------------------------------------------------------------- propuesta
def propose(challenge_id: int, analysis_id: int) -> None:
    """Tras cada análisis se propone (gratis) el entregable de la solución ganadora. Queda esperando tu aprobación."""
    with session_scope() as db:
        an = db.get(DeptAnalysis, analysis_id)
        if an is None or an.winner_proposal_id is None:
            return
        if db.scalar(select(Deliverable.id).where(Deliverable.analysis_id == analysis_id)):
            return
        c = db.get(Challenge, challenge_id)
        dept = db.get(Department, an.department_id) if an.department_id else None
        p = db.get(Proposal, an.winner_proposal_id)
        kind = kind_for(dept)
        project = _repo_project(db, c.project_ids or []) if kind == "codigo" else None
        db.add(Deliverable(
            challenge_id=challenge_id, analysis_id=analysis_id, department_id=an.department_id, proposal_id=p.id,
            project_id=project.id if project else None, kind=kind, status="propuesto",
            title=f"{p.title}"[:250], plan=plan_text(kind, dept, p, project),
        ))


def plan_text(kind: str, dept: Department | None, p: Proposal, project: Project | None) -> str:
    who = (p.agent_snapshot or {}).get("name", "el agente")
    if kind == "codigo":
        where = (f"en el repositorio **{project.repo_full_name}** en una rama nueva y te abrirá un **Pull Request** para que lo "
                 "revises. No se fusiona nada en tu código sin que tú lo aceptes en GitHub.") if project else \
                "como archivos descargables (.zip). Vincula el desafío a un proyecto con repositorio para que abra un Pull Request."
        return f"{dept.name if dept else 'El departamento'} implementará «{p.title}» (de {who}) {where}"
    if kind == "hoja":
        return (f"{dept.name if dept else 'El departamento'} preparará un Excel (.xlsx) con fórmulas y un informe en Word "
                f"para llevar a cabo «{p.title}» (de {who}).")
    return f"{dept.name if dept else 'El departamento'} redactará un informe en Word (.docx) para llevar a cabo «{p.title}» (de {who})."


def _repo_project(db, project_ids: list[int]) -> Project | None:
    for pid in project_ids:
        pr = db.get(Project, pid)
        if pr and pr.repo_full_name:
            return pr
    return None


# ---------------------------------------------------------------- modelo
def _resolve_model(db, dept: Department | None, proposal: Proposal | None, simulation: bool):
    if simulation:
        return ModelSpec("simulacion", "simulacion", "", 1500, 0, 0, "Simulación"), None
    s = db.scalar(select(HRSettings).limit(1))
    candidates = []
    if dept and dept.executor_model_id:
        candidates.append(db.get(ModelConfig, dept.executor_model_id))
    if dept and dept.moderator_model_id:
        candidates.append(db.get(ModelConfig, dept.moderator_model_id))
    if s and s.moderator_model_id:
        candidates.append(db.get(ModelConfig, s.moderator_model_id))
    if s and s.default_agent_model_id:
        candidates.append(db.get(ModelConfig, s.default_agent_model_id))
    for m in candidates:
        if m is None or not m.active:
            continue
        key = None
        if m.provider != "simulacion":
            k = db.get(ApiKey, m.default_key_id) if m.default_key_id else None
            k = k or db.scalar(select(ApiKey).where(ApiKey.provider == m.provider).order_by(ApiKey.id))
            key = decrypt_secret(k.encrypted_value) if k else None
            if not key and m.provider != "openai_compatible":
                continue  # sin clave: probar el siguiente
        return ModelSpec(m.provider, m.model_name, m.base_url or "", m.max_tokens, m.price_in, m.price_out, m.label,
                         m.reasoning_effort or ""), key
    raise LLMError("No hay ningún modelo con clave para generar el entregable. Añade una clave en RRHH → Claves API.")


async def _ask(d: Deliverable, spec: ModelSpec, key, system: str, user: str, max_tokens: int, simulate) -> tuple[str, float]:
    res = await complete(spec, key, system, user, temperature=0.3, simulate=simulate, max_tokens=max_tokens)
    cost = spec.cost(res.tokens_in, res.tokens_out)
    with session_scope() as db:
        db.add(LLMCall(challenge_id=d.challenge_id, department_id=d.department_id, stage="entregable",
                       model_label=spec.label, tokens_in=res.tokens_in, tokens_out=res.tokens_out, cost_usd=cost))
        db.execute(update(Deliverable).where(Deliverable.id == d.id).values(cost_usd=Deliverable.cost_usd + cost))
        db.execute(update(Challenge).where(Challenge.id == d.challenge_id).values(
            cost_usd=Challenge.cost_usd + cost, tokens_in=Challenge.tokens_in + res.tokens_in,
            tokens_out=Challenge.tokens_out + res.tokens_out))
    if res.truncated:
        res.text += "\n"  # el JSON se repara después si hace falta
    return res.text, cost


# ---------------------------------------------------------------- generación
async def generate(did: int) -> None:
    try:
        await _generate(did)
    except Exception as exc:  # noqa: BLE001 - se muestra en la app
        with session_scope() as db:
            d = db.get(Deliverable, did)
            if d is not None:
                d.status, d.error, d.finished_at = "error", str(exc)[:2000], datetime.now(timezone.utc)


async def _generate(did: int) -> None:
    with session_scope() as db:
        d = db.get(Deliverable, did)
        if d is None:
            return
        c = db.get(Challenge, d.challenge_id)
        dept = db.get(Department, d.department_id) if d.department_id else None
        p = db.get(Proposal, d.proposal_id) if d.proposal_id else None
        an = db.get(DeptAnalysis, d.analysis_id) if d.analysis_id else None
        project = db.get(Project, d.project_id) if d.project_id else None
        s = db.scalar(select(HRSettings).limit(1))
        ctx = {
            "company": s.company_context if s else "", "language": (s.language if s else "español"),
            "challenge": f"{c.title}\n{c.prompt}" + (f"\n\nContexto: {c.context}" if c.context else ""),
            "dept": dept.name if dept else "Departamento", "slug": dept.slug if dept else "",
            "solution": f"«{p.title}» de {(p.agent_snapshot or {}).get('name', '')}\n{p.summary}\n\n{p.content}\n\n"
                        f"Riesgos: {'; '.join(p.risks or [])}" if p else "",
            "moderator": (f"Recomendación del moderador: {an.recommendation}\nPróximos pasos: {'; '.join(an.next_steps or [])}"
                          if an else ""),
            "instructions": d.instructions, "simulation": bool(c.simulation),
            "project": {"name": project.name, "repo": project.repo_full_name, "knowledge": project.knowledge or "",
                        "tree": project.file_tree or ""} if project else None,
        }
        spec, key = _resolve_model(db, dept, p, bool(c.simulation))
        d.status, d.error, d.model_label = "generando", "", spec.label
        kind, d_snapshot = d.kind, SimpleNamespace(id=d.id, challenge_id=d.challenge_id, department_id=d.department_id)
    out = FILES_DIR / str(did)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    if kind == "codigo":
        result = await _gen_code(d_snapshot, spec, key, ctx, out)
    elif kind == "hoja":
        result = await _gen_sheet(d_snapshot, spec, key, ctx, out)
    else:
        result = await _gen_report(d_snapshot, spec, key, ctx, out)
    files = [{"name": f.name, "size": f.stat().st_size, "mime": _mime(f.name)} for f in sorted(out.iterdir()) if f.is_file()]
    with session_scope() as db:
        d = db.get(Deliverable, did)
        d.status, d.finished_at, d.files = "listo", datetime.now(timezone.utc), files
        for k, v in result.items():
            setattr(d, k, v)


def _system(ctx: dict, role: str) -> str:
    return (f"{ctx['company']}\n\nEres el equipo de {ctx['dept']} de MiEmpresa y ahora toca EJECUTAR la solución que ganó "
            f"el debate: {role}. Sé concreto y profesional; nada de generalidades. Idioma: {ctx['language']}.")


def _base_user(ctx: dict) -> str:
    parts = [f"DESAFÍO:\n{ctx['challenge']}", f"SOLUCIÓN GANADORA:\n{ctx['solution']}", ctx["moderator"],
             f"QUÉ DEBE CONTENER:\n{GUIDES.get(ctx['slug'], GENERIC_GUIDE)}"]
    if ctx["project"] and ctx["project"]["knowledge"]:
        parts.append(f"FICHA DEL PROYECTO {ctx['project']['name']}:\n{ctx['project']['knowledge'][:6000]}")
    if ctx["instructions"]:
        parts.append(f"INDICACIONES DEL FUNDADOR (prioritarias):\n{ctx['instructions']}")
    return "\n\n".join(x for x in parts if x)


# ---------- informe
async def _gen_report(d, spec, key, ctx, out: Path) -> dict:
    user = _base_user(ctx) + ("\n\nDevuelve SOLO este JSON: {\"titulo\": \"...\", \"resumen\": \"3-4 frases\", "
                              "\"documento\": \"el documento completo en markdown (títulos ##, listas, tablas)\"}")
    text, _ = await _ask(d, spec, key, _system(ctx, "redactar el documento final"), user, 12000,
                         lambda: _sim_report(ctx))
    data = extract_json(text)
    title = str(data.get("titulo") or "Informe")[:200]
    md = str(data.get("documento") or "")
    (out / f"{_slug(title)}.md").write_text(f"# {title}\n\n{md}", encoding="utf-8")
    md_to_docx(title, md, out / f"{_slug(title)}.docx")
    return {"title": title, "summary": str(data.get("resumen", "")), "content_md": md}


# ---------- hoja de cálculo
async def _gen_sheet(d, spec, key, ctx, out: Path) -> dict:
    user = _base_user(ctx) + (
        "\n\nDevuelve SOLO este JSON: {\"titulo\": \"...\", \"resumen\": \"3-4 frases\", "
        "\"hojas\": [{\"nombre\": \"máx. 28 caracteres\", \"columnas\": [\"...\"], \"filas\": [[\"texto\", 123, \"=B2*C2\"]], "
        "\"notas\": \"cómo usar esta hoja\"}], \"documento\": \"informe en markdown que explica el contenido y cómo usarlo\"}\n"
        "Reglas de las hojas: la fila 1 son las columnas, así que la primera fila de datos es la 2. Las fórmulas empiezan por "
        "= y usan referencias de Excel en inglés (SUM, AVERAGE, IF…); para usar otra hoja: 'Nombre hoja'!B3. Números como "
        "números, no como texto. Máximo 4 hojas y 60 filas por hoja.")
    text, _ = await _ask(d, spec, key, _system(ctx, "preparar las hojas de cálculo"), user, 14000, lambda: _sim_sheet(ctx))
    data = extract_json(text)
    title = str(data.get("titulo") or "Hoja de cálculo")[:200]
    sheets = [s for s in (data.get("hojas") or []) if isinstance(s, dict)][:4]
    build_xlsx(title, sheets, out / f"{_slug(title)}.xlsx")
    md = str(data.get("documento") or "")
    (out / f"{_slug(title)}-informe.md").write_text(f"# {title}\n\n{md}", encoding="utf-8")
    md_to_docx(title, md, out / f"{_slug(title)}-informe.docx")
    preview = {"sheets": [{"name": str(s.get("nombre", "Hoja"))[:28], "columns": s.get("columnas") or [],
                           "rows": (s.get("filas") or [])[:25], "notes": s.get("notas", "")} for s in sheets]}
    return {"title": title, "summary": str(data.get("resumen", "")), "content_md": md, "preview": preview}


# ---------- código
FILE_BLOCK = re.compile(r"^=== ARCHIVO: (.+?) \((crear|modificar|borrar)\) ===\n(.*?)^=== FIN ===", re.M | re.S)


async def _gen_code(d, spec, key, ctx, out: Path) -> dict:
    project = ctx["project"]
    token = None
    with session_scope() as db:
        token = github_token(db)
    sources: dict[str, str] = {}
    head = None
    if project and project["repo"]:
        head = await _gh_head(project["repo"], token)
        # Paso 1: qué archivos necesita leer
        user1 = (_base_user(ctx) + f"\n\nESTRUCTURA DEL REPOSITORIO:\n{project['tree'][:12000]}\n\n"
                 f"Para implementar la solución, ¿qué archivos existentes necesitas leer? (máx. {MAX_CODE_FILES}). "
                 "Devuelve SOLO: {\"leer\": [\"ruta/archivo\"]}")
        text, _ = await _ask(d, spec, key, _system(ctx, "planificar los cambios de código"), user1, 1500,
                             lambda: {"leer": _sim_pick(project["tree"])})
        wanted = [str(x).strip().lstrip("/") for x in (extract_json(text).get("leer") or [])][:MAX_CODE_FILES]
        total = 0
        async with httpx.AsyncClient(timeout=40, headers=_gh_headers(token), follow_redirects=True) as c:
            for path in wanted:
                if not _safe_path(path):
                    continue
                r = await c.get(f"https://raw.githubusercontent.com/{project['repo']}/{head['sha']}/{path}")
                if r.status_code == 200 and total + len(r.text) <= MAX_READ_CHARS * 3:
                    sources[path] = r.text[:MAX_READ_CHARS]
                    total += len(sources[path])
    files_txt = "\n\n".join(f"===== {p} =====\n{t}" for p, t in sources.items()) or "(sin repositorio: crea los archivos desde cero)"
    user2 = (_base_user(ctx) + f"\n\nARCHIVOS ACTUALES:\n{files_txt}\n\n"
             "Implementa la solución. Responde EXACTAMENTE con este formato:\n"
             "1) Primero un JSON en una línea: {\"titulo\": \"título del cambio\", \"resumen\": \"qué hace\", "
             "\"descripcion_pr\": \"descripción en markdown para el Pull Request\", \"pasos_prueba\": [\"...\"]}\n"
             "2) Después, por cada archivo:\n=== ARCHIVO: ruta/del/archivo (crear|modificar|borrar) ===\n"
             "<contenido COMPLETO del archivo final; vacío si se borra>\n=== FIN ===\n"
             f"Máximo {MAX_CODE_FILES} archivos. Cambios mínimos y coherentes con el estilo del proyecto. Nunca toques "
             "secretos (.env, claves) ni workflows de despliegue salvo que la solución lo exija.")
    text, _ = await _ask(d, spec, key, _system(ctx, "escribir el código"), user2, 32000, lambda: _sim_code(ctx))
    meta_part = text.split("=== ARCHIVO:", 1)[0]
    try:
        meta = extract_json(meta_part)
    except ValueError:
        meta = {}
    changes = []
    for m in FILE_BLOCK.finditer(text if text.endswith("\n") else text + "\n"):
        path, action, body = m.group(1).strip().lstrip("/"), m.group(2), m.group(3)
        if _safe_path(path) and len(changes) < MAX_CODE_FILES:
            changes.append({"path": path, "action": action, "content": body})
    if not changes:
        raise LLMError("El modelo no devolvió ningún archivo. Prueba a relanzar con indicaciones más concretas.")
    title = str(meta.get("titulo") or "Cambios de código")[:200]
    steps = [str(x) for x in (meta.get("pasos_prueba") or [])]
    pr_body = str(meta.get("descripcion_pr") or meta.get("resumen") or "")

    # Archivos descargables: .zip + CAMBIOS.md
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
        for ch in changes:
            if ch["action"] != "borrar":
                z.writestr(ch["path"], ch["content"])
    (out / "codigo.zip").write_bytes(zbuf.getvalue())
    md = (f"{pr_body}\n\n## Archivos\n" + "\n".join(f"- `{c['path']}` ({c['action']})" for c in changes) +
          ("\n\n## Cómo probarlo\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)) if steps else ""))
    (out / "CAMBIOS.md").write_text(f"# {title}\n\n{md}", encoding="utf-8")

    result = {"title": title, "summary": str(meta.get("resumen", "")), "content_md": md,
              "preview": {"files": [{"path": c["path"], "action": c["action"], "content": c["content"][:6000],
                                     "original": sources.get(c["path"], "")[:6000]} for c in changes]}}
    if project and project["repo"] and head and not ctx["simulation"]:
        if not token:
            result["error"] = ("Código listo para descargar. Para que abra un Pull Request, añade en RRHH un token de GitHub "
                               "con permiso de escritura (Contents y Pull requests: Read and write).")
        else:
            try:
                branch, url = await _gh_pull_request(project["repo"], token, head, changes, title, md, d.id)
                result.update(branch=branch, pr_url=url)
            except Exception as exc:  # noqa: BLE001
                result["error"] = f"Código listo para descargar, pero no se pudo abrir el Pull Request: {exc}"
    return result


async def _gh_head(repo: str, token: str | None) -> dict:
    async with httpx.AsyncClient(timeout=30, headers=_gh_headers(token)) as c:
        r = await c.get(f"{GH}/repos/{repo}")
        r.raise_for_status()
        branch = r.json().get("default_branch") or "main"
        r = await c.get(f"{GH}/repos/{repo}/commits/{branch}")
        r.raise_for_status()
        j = r.json()
        return {"branch": branch, "sha": j["sha"], "tree": j["commit"]["tree"]["sha"]}


async def _gh_pull_request(repo, token, head, changes, title, body, did) -> tuple[str, str]:
    """Crea una rama nueva con un commit y abre un Pull Request. Nunca toca la rama principal."""
    branch = f"miempresa/entregable-{did}-{datetime.now().strftime('%Y%m%d%H%M')}"
    async with httpx.AsyncClient(timeout=60, headers=_gh_headers(token)) as c:
        tree = []
        for ch in changes:
            if ch["action"] == "borrar":
                tree.append({"path": ch["path"], "mode": "100644", "type": "blob", "sha": None})
                continue
            r = await c.post(f"{GH}/repos/{repo}/git/blobs",
                             json={"content": base64.b64encode(ch["content"].encode()).decode(), "encoding": "base64"})
            _gh_ok(r, "crear archivos")
            tree.append({"path": ch["path"], "mode": "100644", "type": "blob", "sha": r.json()["sha"]})
        r = await c.post(f"{GH}/repos/{repo}/git/trees", json={"base_tree": head["tree"], "tree": tree})
        _gh_ok(r, "crear el árbol")
        r = await c.post(f"{GH}/repos/{repo}/git/commits",
                         json={"message": f"{title}\n\nGenerado por MiEmpresa (entregable #{did}).", "tree": r.json()["sha"],
                               "parents": [head["sha"]]})
        _gh_ok(r, "crear el commit")
        r = await c.post(f"{GH}/repos/{repo}/git/refs", json={"ref": f"refs/heads/{branch}", "sha": r.json()["sha"]})
        _gh_ok(r, "crear la rama")
        r = await c.post(f"{GH}/repos/{repo}/pulls", json={
            "title": f"[MiEmpresa] {title}", "head": branch, "base": head["branch"],
            "body": f"{body}\n\n---\n_Generado por MiEmpresa a partir de la solución aprobada. Revísalo antes de fusionar._"})
        _gh_ok(r, "abrir el Pull Request")
        return branch, r.json()["html_url"]


def _gh_ok(r: httpx.Response, what: str) -> None:
    if r.status_code in (401, 403, 404):
        raise RuntimeError(f"GitHub no dejó {what} ({r.status_code}): el token necesita permiso de escritura "
                           "en Contents y Pull requests para este repositorio")
    if r.status_code >= 400:
        raise RuntimeError(f"GitHub no dejó {what} ({r.status_code}): {r.text[:200]}")


def _safe_path(path: str) -> bool:
    return bool(path) and not path.startswith("/") and ".." not in path.split("/") and not _is_secret(path) \
        and not path.startswith(".git/")


# ---------------------------------------------------------------- documentos
def md_to_docx(title: str, md: str, path: Path) -> None:
    """Markdown sencillo → Word: títulos, listas, tablas, negritas y citas."""
    from docx import Document
    from docx.shared import Pt, RGBColor

    doc = Document()
    styles = doc.styles["Normal"]
    styles.font.name, styles.font.size = "Calibri", Pt(11)
    h = doc.add_heading(title, 0)
    h.runs[0].font.color.rgb = RGBColor(0x4C, 0x1D, 0x95)
    doc.add_paragraph(f"MiEmpresa · {datetime.now().strftime('%d/%m/%Y')}").runs[0].font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
            rows = [line]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            ncol = max(len(r) for r in cells)
            t = doc.add_table(rows=len(cells), cols=ncol)
            t.style = "Light Grid Accent 1"
            for ri, r in enumerate(cells):
                for ci in range(ncol):
                    _runs(t.cell(ri, ci).paragraphs[0], r[ci] if ci < len(r) else "", bold=ri == 0)
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            doc.add_heading(m.group(2).strip("# "), min(len(m.group(1)), 3))
        elif re.match(r"^\s*[-*•]\s+", line):
            _runs(doc.add_paragraph(style="List Bullet"), re.sub(r"^\s*[-*•]\s+", "", line))
        elif re.match(r"^\s*\d+[.)]\s+", line):
            _runs(doc.add_paragraph(style="List Number"), re.sub(r"^\s*\d+[.)]\s+", "", line))
        elif line.startswith(">"):
            _runs(doc.add_paragraph(style="Intense Quote"), line.lstrip("> "))
        elif line.strip() in ("---", "***"):
            doc.add_paragraph("")
        elif line.strip():
            _runs(doc.add_paragraph(), line)
        i += 1
    doc.save(path)


def _runs(par, text: str, bold: bool = False) -> None:
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            par.add_run(part[2:-2]).bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1])
            r.font.name = "Consolas"
        else:
            par.add_run(part).bold = bold


def build_xlsx(title: str, sheets: list[dict], path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    used = set()
    for s in sheets or [{"nombre": "Hoja1", "columnas": ["Sin datos"], "filas": []}]:
        name = re.sub(r"[\[\]:*?/\\]", "", str(s.get("nombre") or "Hoja"))[:28] or "Hoja"
        while name in used:
            name = name[:25] + f" {len(used)}"
        used.add(name)
        ws = wb.create_sheet(name)
        cols = [str(c) for c in (s.get("columnas") or [])]
        ws.append(cols)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="4C1D95")
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        for row in (s.get("filas") or [])[:200]:
            if isinstance(row, list):
                ws.append([_cell(v) for v in row])
        for idx, col in enumerate(cols, 1):
            width = max([len(col)] + [len(str(ws.cell(r, idx).value or "")) for r in range(2, min(ws.max_row, 60) + 1)])
            ws.column_dimensions[get_column_letter(idx)].width = min(max(10, width + 2), 60)
        ws.freeze_panes = "A2"
        if s.get("notas"):
            ws.cell(ws.max_row + 2, 1, f"Notas: {s['notas']}").font = Font(italic=True, color="64748B")
    wb.properties.title = title
    wb.save(path)


def _cell(v):
    if isinstance(v, (int, float)) or v is None:
        return v
    t = str(v).strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", t):
        return float(t) if "." in t else int(t)
    return t


def _slug(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "entregable"


def _mime(name: str) -> str:
    return {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "zip": "application/zip", "md": "text/markdown"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")


# ---------------------------------------------------------------- descargas
def download_token(did: int, name: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=10)
    return jwt.encode({"typ": "dl", "d": did, "f": name, "exp": exp}, config.SECRET_KEY, "HS256")


def check_download_token(token: str) -> tuple[int, str] | None:
    try:
        data = jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return (int(data["d"]), str(data["f"])) if data.get("typ") == "dl" else None


def file_path(did: int, name: str) -> Path | None:
    base = (FILES_DIR / str(did)).resolve()
    p = (base / name).resolve()
    return p if p.parent == base and p.is_file() else None


# ---------------------------------------------------------------- cola
def claim() -> int | None:
    with session_scope() as db:
        d = db.scalar(select(Deliverable).where(Deliverable.status == "aprobado").order_by(Deliverable.id).limit(1))
        if d is None:
            return None
        d.status = "generando"
        return d.id


def recover() -> None:
    with session_scope() as db:
        for d in db.scalars(select(Deliverable).where(Deliverable.status == "generando")):
            d.status = "aprobado"


# ---------------------------------------------------------------- simulación
def _sim_report(ctx):
    md = (f"## Resumen ejecutivo\n(Simulación) Documento de **{ctx['dept']}** para llevar a cabo la solución ganadora.\n\n"
          "## Puntos clave\n- Primer punto concreto\n- Segundo punto concreto\n\n"
          "| Acción | Responsable | Plazo |\n|---|---|---|\n| Validar supuestos | Fundador | 1 semana |\n"
          "| Ejecutar piloto | Fundador | 2 semanas |\n\n## Próximos pasos\n1. Revisar este documento\n2. Decidir")
    return {"titulo": f"Informe de {ctx['dept']}", "resumen": "(Simulación) Informe de ejemplo.", "documento": md}


def _sim_sheet(ctx):
    return {"titulo": f"Modelo de {ctx['dept']}", "resumen": "(Simulación) Hoja de ejemplo con fórmulas.",
            "hojas": [{"nombre": "Supuestos", "columnas": ["Concepto", "Valor"],
                       "filas": [["Precio mensual (€)", 4.99], ["Usuarios mes 1", 100], ["Crecimiento mensual", 0.15]]},
                      {"nombre": "Proyección", "columnas": ["Mes", "Usuarios", "Ingresos (€)"],
                       "filas": [[1, "=Supuestos!B3", "=B2*Supuestos!B2"], [2, "=B2*(1+Supuestos!B4)", "=B3*Supuestos!B2"],
                                 [3, "=B3*(1+Supuestos!B4)", "=B4*Supuestos!B2"]], "notas": "Cambia los supuestos."}],
            "documento": "## Cómo usarlo\n(Simulación) Cambia la hoja **Supuestos** y la proyección se recalcula."}


def _sim_pick(tree: str) -> list[str]:
    return [p for p in tree.splitlines() if p.lower().startswith("readme")][:1]


def _sim_code(ctx):
    meta = {"titulo": "Cambio de ejemplo", "resumen": "(Simulación) Añade un archivo de notas.",
            "descripcion_pr": "(Simulación) Pull Request de ejemplo.", "pasos_prueba": ["Abrir el archivo"]}
    return {"__raw__": json.dumps(meta, ensure_ascii=False) + "\n=== ARCHIVO: docs/MIEMPRESA.md (crear) ===\n"
            "# Notas de MiEmpresa\n\nCambio generado en simulación.\n=== FIN ===\n"}
