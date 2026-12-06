"""Conocimiento de los proyectos: lee el repo de GitHub (o una carpeta del servidor, solo lectura)
y genera una «ficha técnica» con un modelo barato. Los agentes reciben esa ficha, no el código entero.

Seguridad:
  - Solo lectura: se usa la API de GitHub (GET) o una carpeta montada como :ro en Docker.
  - Nunca se leen archivos de secretos (.env, claves, keystores…) y se tapan valores con pinta de secreto.
  - El token de GitHub se guarda cifrado en la bóveda de RRHH (proveedor «github»).
"""
from __future__ import annotations

import fnmatch
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from sqlalchemy import select

from .db import session_scope
from .llm import LLMError, complete
from .models import ApiKey, HRSettings, LLMCall, ModelConfig, Project
from .security import decrypt_secret

PROJECTS_DIR = Path(os.environ.get("MIEMPRESA_PROJECTS_DIR", "/proyectos"))
GH = "https://api.github.com"
MAX_FILES = 14
MAX_FILE_CHARS = 6000
MAX_TOTAL_CHARS = 45000
AUTO_SYNC_HOURS = 12

SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".gradle", ".idea", "vendor", "__pycache__", ".next",
             "venv", ".venv", "target", "Pods", ".dart_tool", "coverage", ".cache", "out", "bin", "obj"}
SECRET_PATTERNS = [".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "id_rsa*",
                   "*secret*", "*credential*", "*password*", "google-services.json", "*.sqlite", "*.db"]
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".mp4", ".mp3", ".wav", ".zip", ".apk",
              ".aab", ".jar", ".so", ".dll", ".exe", ".pdf", ".ttf", ".woff", ".woff2", ".lock", ".bin", ".onnx", ".pt"}
# Archivos que mejor explican un proyecto, por prioridad
KEY_FILES = ["README.md", "readme.md", "README", "CLAUDE.md", "AGENTS.md", "package.json", "requirements.txt",
             "pyproject.toml", "docker-compose.yml", "docker-compose.yaml", "Dockerfile", "app/build.gradle",
             "app/build.gradle.kts", "build.gradle", "build.gradle.kts", "settings.gradle", "pubspec.yaml",
             "Cargo.toml", "go.mod", "app/src/main/AndroidManifest.xml", "capacitor.config.json",
             "capacitor.config.ts", ".github/workflows/*.yml", "docs/*.md", "*/package.json", "*/README.md",
             "backend/requirements.txt", "apps/*/package.json"]
SECRET_LINE = re.compile(r"(?i)((?:api[_-]?key|secret|password|passwd|token|private[_-]?key)[\"']?\s*[:=]\s*[\"']?)([^\s\"',]{6,})")


class SyncError(Exception):
    pass


def _is_secret(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    return any(fnmatch.fnmatch(name, p) for p in SECRET_PATTERNS)


def _useful(path: str) -> bool:
    parts = path.split("/")
    if any(p in SKIP_DIRS for p in parts):
        return False
    return Path(path).suffix.lower() not in BINARY_EXT and not _is_secret(path)


def _redact(text: str) -> str:
    return SECRET_LINE.sub(lambda m: m.group(1) + "***", text)


def _pick_files(paths: list[str]) -> list[str]:
    chosen: list[str] = []
    for pattern in KEY_FILES:
        for p in sorted(paths, key=lambda x: (x.count("/"), x)):
            if fnmatch.fnmatch(p, pattern) and p not in chosen and _useful(p):
                chosen.append(p)
            if len(chosen) >= MAX_FILES:
                return chosen
    return chosen


def _tree_text(paths: list[str], limit: int = 350) -> str:
    useful = [p for p in paths if _useful(p) or p.endswith("/")]
    lines = sorted(useful)[:limit]
    extra = len(useful) - len(lines)
    return "\n".join(lines) + (f"\n… y {extra} archivos más" if extra > 0 else "")


# ------------------------------------------------------------------ GitHub
def github_token(db) -> str | None:
    k = db.scalar(select(ApiKey).where(ApiKey.provider == "github").order_by(ApiKey.id))
    return decrypt_secret(k.encrypted_value) if k else None


def _gh_headers(token: str | None) -> dict:
    h = {"accept": "application/vnd.github+json", "user-agent": "MiEmpresa"}
    if token:
        h["authorization"] = f"Bearer {token}"
    return h


async def list_github_repos(token: str | None, owner: str = "") -> list[dict]:
    async with httpx.AsyncClient(timeout=30) as c:
        if token and not owner:
            url, params = f"{GH}/user/repos", {"per_page": 100, "sort": "pushed", "affiliation": "owner"}
        elif owner:
            url, params = f"{GH}/users/{owner}/repos", {"per_page": 100, "sort": "pushed"}
        else:
            raise SyncError("Indica tu usuario de GitHub o añade un token de GitHub en RRHH → Claves API")
        r = await c.get(url, headers=_gh_headers(token), params=params)
    if r.status_code == 404:
        raise SyncError("No existe ese usuario de GitHub")
    if r.status_code in (401, 403):
        raise SyncError(f"GitHub rechazó la petición ({r.status_code}). Revisa el token o espera (límite de peticiones).")
    r.raise_for_status()
    return [{"full_name": x["full_name"], "name": x["name"], "description": x.get("description") or "",
             "private": x.get("private", False), "language": x.get("language") or "", "pushed_at": x.get("pushed_at"),
             "html_url": x.get("html_url")} for x in r.json()]


async def _collect_github(full: str, token: str | None, known_commit: str) -> dict:
    async with httpx.AsyncClient(timeout=40, headers=_gh_headers(token), follow_redirects=True) as c:
        r = await c.get(f"{GH}/repos/{full}")
        if r.status_code == 404:
            raise SyncError("Repo no encontrado. Si es privado, añade un token de GitHub de solo lectura en RRHH.")
        if r.status_code in (401, 403):
            raise SyncError(f"GitHub rechazó la petición ({r.status_code}). Revisa el token o espera (límite de peticiones).")
        r.raise_for_status()
        repo = r.json()
        branch = repo.get("default_branch") or "main"
        r = await c.get(f"{GH}/repos/{full}/commits/{branch}")
        if r.status_code == 409:
            raise SyncError("El repositorio está vacío")
        r.raise_for_status()
        commit = r.json()
        sha = commit["sha"]
        meta = {"description": repo.get("description") or "", "private": repo.get("private"), "branch": branch,
                "pushed_at": repo.get("pushed_at"), "sha": sha,
                "commit_msg": (commit.get("commit", {}).get("message") or "").split("\n")[0][:300],
                "commit_date": commit.get("commit", {}).get("committer", {}).get("date")}
        if sha == known_commit:
            return {"unchanged": True, **meta}
        langs = (await c.get(f"{GH}/repos/{full}/languages")).json()
        tr = await c.get(f"{GH}/repos/{full}/git/trees/{sha}", params={"recursive": "1"})
        tr.raise_for_status()
        paths = [t["path"] + ("/" if t["type"] == "tree" else "") for t in tr.json().get("tree", [])
                 if not any(part in SKIP_DIRS for part in t["path"].split("/"))]
        files = {}
        total = 0
        for p in _pick_files([x for x in paths if not x.endswith("/")]):
            fr = await c.get(f"https://raw.githubusercontent.com/{full}/{sha}/{p}")
            if fr.status_code != 200:
                continue
            text = _redact(fr.text[:MAX_FILE_CHARS])
            if total + len(text) > MAX_TOTAL_CHARS:
                break
            files[p] = text
            total += len(text)
        commits_r = await c.get(f"{GH}/repos/{full}/commits", params={"per_page": 15})
        recent = [x.get("commit", {}).get("message", "").split("\n")[0][:140] for x in commits_r.json()] \
            if commits_r.status_code == 200 else []
    return {"unchanged": False, "languages": langs, "paths": paths, "files": files, "recent": recent, **meta}


def _collect_local(rel: str, known_commit: str) -> dict:
    root = PROJECTS_DIR.resolve()
    base = (root / rel).resolve()
    if root not in base.parents and base != root:
        raise SyncError("Ruta no permitida")
    if not base.is_dir():
        raise SyncError(f"No existe la carpeta «{rel}» dentro de la carpeta de proyectos del servidor")
    # «versión» = fecha de modificación más reciente (barato y sin git)
    paths, newest = [], 0.0
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".") or d == ".github"]
        for f in filenames:
            full = Path(dirpath) / f
            relp = str(full.relative_to(base))
            paths.append(relp)
            try:
                newest = max(newest, full.stat().st_mtime)
            except OSError:
                pass
        if len(paths) > 20000:
            break
    sha = f"local-{int(newest)}"
    meta = {"description": "", "private": True, "branch": "", "pushed_at": None, "sha": sha,
            "commit_msg": "carpeta del servidor", "commit_date": None}
    if sha == known_commit:
        return {"unchanged": True, **meta}
    files, total = {}, 0
    for p in _pick_files(paths):
        try:
            text = _redact((base / p).read_text(errors="ignore")[:MAX_FILE_CHARS])
        except OSError:
            continue
        if total + len(text) > MAX_TOTAL_CHARS:
            break
        files[p] = text
        total += len(text)
    exts: dict[str, int] = {}
    for p in paths:
        e = Path(p).suffix.lower().lstrip(".")
        if e and _useful(p):
            exts[e] = exts.get(e, 0) + 1
    return {"unchanged": False, "languages": dict(sorted(exts.items(), key=lambda x: -x[1])[:8]), "paths": paths,
            "files": files, "recent": [], **meta}


def list_local_folders() -> list[str]:
    if not PROJECTS_DIR.is_dir():
        return []
    return sorted(p.name for p in PROJECTS_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))


# --------------------------------------------------------------- resumen
def _fallback_knowledge(name: str, data: dict) -> str:
    readme = next((v for k, v in data["files"].items() if k.lower().startswith("readme")), "")
    langs = ", ".join(data.get("languages", {}).keys())
    return (f"**{name}** ({langs})\n\n{data.get('description', '')}\n\nÚltimo cambio: {data.get('commit_msg', '')}\n\n"
            f"Extracto del README:\n\n{readme[:3500]}")


async def _summarize(db_model: ModelConfig | None, key: str | None, name: str, data: dict):
    from .llm import ModelSpec

    if db_model is None or (not key and db_model.provider not in ("simulacion", "openai_compatible")):
        return _fallback_knowledge(name, data), 0, 0, 0.0, ""
    if db_model.provider == "simulacion":
        return _fallback_knowledge(name, data), 0, 0, 0.0, "Simulación"
    spec = ModelSpec(db_model.provider, db_model.model_name, db_model.base_url or "", 2200, db_model.price_in,
                     db_model.price_out, db_model.label, db_model.reasoning_effort or "")
    files_txt = "\n\n".join(f"===== {p} =====\n{t}" for p, t in data["files"].items())
    system = ("Eres un analista técnico. Lees un proyecto de software y escribes una ficha para que un equipo de "
              "consultores (finanzas, marketing, legal, seguridad, programación…) pueda opinar sobre él sin ver el "
              "código. Sé factual: si algo no aparece en los archivos, di que no consta. Responde en español, "
              "en markdown, máximo 700 palabras.")
    user = (f"PROYECTO: {name}\nDescripción: {data.get('description', '')}\nLenguajes: {data.get('languages')}\n"
            f"Último cambio: {data.get('commit_msg')} ({data.get('commit_date')})\n"
            f"Commits recientes:\n" + "\n".join(f"- {m}" for m in data.get("recent", [])) +
            f"\n\nESTRUCTURA (parcial):\n{_tree_text(data['paths'], 200)}\n\nARCHIVOS CLAVE:\n{files_txt}\n\n"
            "Escribe la ficha con estas secciones: **Qué es y para quién**, **Estado actual** (qué está hecho, qué "
            "falta, señales de madurez), **Tecnología** (stack, plataformas, servicios externos, IA que usa), "
            "**Funcionalidades principales**, **Datos y privacidad** (qué datos personales maneja), "
            "**Monetización** (si consta), **Riesgos y deuda técnica visibles**.")
    res = await complete(spec, key, system, user, temperature=0.2, simulate=dict)
    return res.text.strip(), res.tokens_in, res.tokens_out, spec.cost(res.tokens_in, res.tokens_out), spec.label


async def sync_project(pid: int, force: bool = False) -> None:
    with session_scope() as db:
        p = db.get(Project, pid)
        if p is None:
            return
        p.sync_status, p.sync_error = "analizando", ""
        name, full, local, known = p.name, (p.repo_full_name or "").strip(), (p.local_path or "").strip(), p.last_commit or ""
        if force or not p.knowledge:
            known = ""
        token = github_token(db)
        s = db.scalar(select(HRSettings).limit(1))
        mid = (s.router_model_id or s.default_agent_model_id) if s else None
        model = db.get(ModelConfig, mid) if mid else None
        key = None
        if model is not None:
            k = db.scalar(select(ApiKey).where(ApiKey.provider == model.provider).order_by(ApiKey.id))
            key = decrypt_secret(k.encrypted_value) if k else None
            db.expunge(model)
    try:
        if full:
            data = await _collect_github(full, token, known)
        elif local:
            data = _collect_local(local, known)
        else:
            raise SyncError("Indica un repositorio de GitHub o una carpeta del servidor")
        if data["unchanged"]:
            with session_scope() as db:
                p = db.get(Project, pid)
                p.sync_status, p.synced_at = "listo", datetime.now(timezone.utc)
            return
        warning = ""
        try:
            knowledge, tin, tout, cost, label = await _summarize(model, key, name, data)
        except LLMError as exc:
            # Sin IA disponible: ficha básica (README + datos del repo) para no dejar al proyecto sin contexto.
            knowledge, tin, tout, cost, label = _fallback_knowledge(name, data), 0, 0, 0.0, ""
            warning = f"Ficha básica (sin resumen de IA): {exc}"[:1000]
        if not label and not warning and model is not None and model.provider != "simulacion":
            warning = "Ficha básica: añade una clave para el modelo de la Dirección y vuelve a analizar."
        with session_scope() as db:
            p = db.get(Project, pid)
            p.knowledge, p.file_tree = knowledge, _tree_text(data["paths"])
            p.languages = data.get("languages") or {}
            p.last_commit, p.last_commit_msg = data["sha"], data.get("commit_msg", "")
            if not p.description and data.get("description"):
                p.description = data["description"]
            p.sync_status, p.synced_at, p.sync_error = "listo", datetime.now(timezone.utc), warning
            p.sync_cost_usd = (p.sync_cost_usd or 0) + cost
            if label:
                db.add(LLMCall(stage="proyecto", model_label=label, tokens_in=tin, tokens_out=tout, cost_usd=cost))
    except (SyncError, LLMError, httpx.HTTPError) as exc:
        with session_scope() as db:
            p = db.get(Project, pid)
            p.sync_status, p.sync_error = "error", str(exc)[:1000]


def claim_project() -> int | None:
    """Siguiente proyecto en cola. También pone en cola los que llevan más de 12 h sin comprobarse."""
    now = datetime.now(timezone.utc)
    with session_scope() as db:
        for p in db.scalars(select(Project).where(Project.auto_sync.is_(True), Project.sync_status.in_(["listo", "error"]))):
            if not (p.repo_full_name or p.local_path):
                continue
            last = p.synced_at.replace(tzinfo=timezone.utc) if p.synced_at and p.synced_at.tzinfo is None else p.synced_at
            if last is None or now - last > timedelta(hours=AUTO_SYNC_HOURS):
                p.sync_status = "cola"
        p = db.scalar(select(Project).where(Project.sync_status == "cola").order_by(Project.id).limit(1))
        if p is None:
            return None
        p.sync_status = "analizando"
        return p.id
