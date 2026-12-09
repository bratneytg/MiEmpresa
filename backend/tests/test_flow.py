"""Prueba de punta a punta en modo simulación (sin API ni coste).

    cd backend && MIEMPRESA_DATA_DIR=/tmp/me-test python -m pytest -q
"""
import asyncio
import os
import tempfile

os.environ.setdefault("MIEMPRESA_DATA_DIR", tempfile.mkdtemp())

from fastapi.testclient import TestClient  # noqa: E402

from app.db import init_db, session_scope  # noqa: E402
from app.engine import run_challenge  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402


def setup_module():
    init_db()
    with session_scope() as db:
        if not db.query(User).first():
            db.add(User(username="jefe", password_hash=hash_password("una-clave-larga")))


def auth(client):
    r = client.post("/api/auth/login", json={"username": "jefe", "password": "una-clave-larga", "device": "test"})
    assert r.status_code == 200, r.text
    tok = r.json()
    return {"authorization": f"Bearer {tok['access_token']}"}, tok


def test_full_flow():
    with TestClient(app) as client:
        assert client.get("/api/overview").status_code == 401
        h, tok = auth(client)
        ov = client.get("/api/overview", headers=h).json()
        assert len(ov["departments"]) == 10
        assert all(len(d["agents"]) == 3 and any(a["is_maverick"] for a in d["agents"]) for d in ov["departments"])

        r = client.post("/api/challenges", headers=h, json={
            "title": "Precio de la suscripción de Ganga",
            "prompt": "¿Cuánto cobrar por la suscripción mensual de Ganga cuando salga al mercado?",
            "simulation": True})
        assert r.status_code == 201
        cid = r.json()["id"]

        asyncio.run(run_challenge(cid))
        c = client.get(f"/api/challenges/{cid}", headers=h).json()
        assert c["status"] == "done", c["error"]
        assert len(c["analyses"]) == 1  # solo el departamento estrictamente necesario
        an = c["analyses"][0]
        fin = next(d for d in ov["departments"] if d["slug"] == "finanzas")
        assert an["department_id"] == fin["id"]
        assert len(an["proposals"]) == 3
        assert sorted(p["rank"] for p in an["proposals"]) == [1, 2, 3]
        assert len(an["debate"]) == 3
        kinds = [e["kind"] for e in c["events"]]
        first_prop = kinds.index("propuesta")
        assert kinds[:first_prop].count("pensando") == 3  # los tres piensan a la vez
        assert all(m["reply_to_agent_id"] and m["kind"] for m in an["debate"])  # conversación con respuestas
        assert c["events"]

        # Solicitudes interdepartamentales → aprobación desde RRHH crea un nuevo desafío solo para ese departamento
        for req in c["requests"]:
            res = client.post(f"/api/hr/requests/{req['id']}/approve", headers=h, json={"simulation": True})
            assert res.status_code == 200
            new = res.json()["challenge"]
            assert new["status"] == "queued"
            break

        # refresh token rotativo
        r2 = client.post("/api/auth/refresh", json={"refresh_token": tok["refresh_token"]})
        assert r2.status_code == 200
        r3 = client.post("/api/auth/refresh", json={"refresh_token": tok["refresh_token"]})
        assert r3.status_code == 401  # reutilización bloqueada


def test_keys_never_returned():
    with TestClient(app) as client:
        h, _ = auth(client)
        r = client.post("/api/hr/keys", headers=h, json={"name": "Principal", "provider": "anthropic",
                                                          "value": "sk-ant-secretisimo-1234"})
        assert r.status_code == 201
        listing = client.get("/api/hr/keys", headers=h).text
        assert "secretisimo" not in listing and "1234" in listing


def test_login_rate_limit():
    with TestClient(app) as client:
        for _ in range(5):
            client.post("/api/auth/login", json={"username": "x", "password": "y"},
                        headers={"x-forwarded-for": "9.9.9.9"})
        r = client.post("/api/auth/login", json={"username": "jefe", "password": "una-clave-larga"},
                        headers={"x-forwarded-for": "9.9.9.9"})
        assert r.status_code == 429


def test_anthropic_provider_shape():
    """Comprueba la petición a Anthropic y el cálculo de coste con un transporte simulado."""
    import json

    import httpx

    from app import llm

    seen = {}

    def handler(request: httpx.Request):
        seen["body"] = json.loads(request.content)
        seen["key"] = request.headers.get("x-api-key")
        return httpx.Response(200, json={
            "content": [{"type": "text", "text": '```json\n{"titulo": "X", "resumen": "ok"}\n```'}],
            "usage": {"input_tokens": 1000, "output_tokens": 500, "cache_read_input_tokens": 0}})

    llm._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    spec = llm.ModelSpec("anthropic", "claude-haiku-5-5", "", 1800, 0.10, 0.50, "Haiku")
    res = asyncio.run(llm.complete(spec, "sk-test", "sistema", "usuario", temperature=0.4, simulate=dict))
    llm._client = None
    assert seen["key"] == "sk-test"
    assert seen["body"]["model"] == "claude-haiku-5-5"
    assert seen["body"]["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert llm.extract_json(res.text)["titulo"] == "X"
    assert abs(spec.cost(res.tokens_in, res.tokens_out) - 0.00035) < 1e-9


def test_openai_protocol_shape():
    """OpenAI: max_completion_tokens + reasoning_effort; si el modelo no admite temperature, se reintenta sin ella."""
    import json

    import httpx

    from app import llm

    bodies = []

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        bodies.append(body)
        if "temperature" in body:
            return httpx.Response(400, json={"error": {"message": "Unsupported parameter: 'temperature'"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": 1}'}}],
                                         "usage": {"prompt_tokens": 100, "completion_tokens": 50}})

    llm._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    spec = llm.ModelSpec("openai", "gpt-6-luna", "", 3000, 0.1, 0.5, "GPT", "low")
    res = asyncio.run(llm.complete(spec, "sk-x", "s", "u", temperature=0.7, simulate=dict))
    llm._client = None
    assert res.tokens_out == 50 and len(bodies) == 2
    assert bodies[0]["max_completion_tokens"] == 3000 and bodies[0]["reasoning_effort"] == "low"
    assert "temperature" not in bodies[1]


def test_plan_and_local_project(tmp_path, monkeypatch):
    from app import projects_sync
    from app.models import Project

    proj = tmp_path / "Ganga"
    (proj / "src").mkdir(parents=True)
    (proj / "README.md").write_text("# Ganga\nRastreador de ofertas. api_key = abcdef123456")
    (proj / "package.json").write_text('{"name": "ganga"}')
    (proj / ".env").write_text("SECRETO=no-debe-leerse")
    (proj / "src" / "app.js").write_text("console.log(1)")
    monkeypatch.setattr(projects_sync, "PROJECTS_DIR", tmp_path)

    with TestClient(app) as client:
        h, _ = auth(client)
        plan = client.get("/api/hr/plan", headers=h).json()
        assert len(plan["rows"]) == 10 and "openai" in plan["missing_keys"]
        assert client.post("/api/hr/plan/apply", headers=h).json()["agents_updated"] == 30
        est = client.get("/api/hr/estimate", headers=h).json()
        assert all(d["cost"] > 0 for d in est["departments"])
        assert client.get("/api/projects/local-folders", headers=h).json()["folders"] == ["Ganga"]
        ganga = client.post("/api/projects", headers=h, json={"name": "Ganga"}).json()
        ganga = next(p for p in client.get("/api/projects", headers=h).json() if p["id"] == ganga["id"])
        r = client.put(f"/api/projects/{ganga['id']}", headers=h, json={**ganga, "local_path": "Ganga"})
        assert r.json()["sync_status"] == "cola"
        assert client.put(f"/api/projects/{ganga['id']}", headers=h, json={**ganga, "local_path": "../etc"}).status_code == 400
        r = client.put(f"/api/projects/{ganga['id']}", headers=h,
                       json={**ganga, "local_path": "", "repo_full_name": "https://github.com/bratneytg/Ganga.git"})
        assert r.json()["repo_full_name"] == "bratneytg/Ganga"
        client.put(f"/api/projects/{ganga['id']}", headers=h, json={**ganga, "local_path": "Ganga", "repo_full_name": ""})

    asyncio.run(projects_sync.sync_project(ganga["id"]))
    with session_scope() as db:
        p = db.get(Project, ganga["id"])
        assert p.sync_status == "listo", p.sync_error
        assert "Rastreador de ofertas" in p.knowledge and "abcdef123456" not in p.knowledge
        assert "SECRETO" not in p.knowledge and ".env" not in p.file_tree
        assert "src/app.js" in p.file_tree


def test_truncated_json_is_repaired():
    from app.llm import extract_json

    cut = '{"titulo": "Plan", "pros": ["a", "b"], "propuesta": "## Pasos\\n1. hacer \\"algo\\" y lue'
    data = extract_json(cut)
    assert data["titulo"] == "Plan" and data["pros"] == ["a", "b"] and data["propuesta"].startswith("## Pasos")


def test_new_department_templates():
    with TestClient(app) as client:
        h, _ = auth(client)
        lab = next(d for d in client.get("/api/hr/departments", headers=h).json() if d["slug"] == "innovacion")
        assert len(lab["agents"]) == 3 and all(a["is_maverick"] for a in lab["agents"])
        models = {m["id"]: m["provider"] for m in client.get("/api/hr/models", headers=h).json()}
        assert len({models[a["model_id"]] for a in lab["agents"]}) == 3  # tres proveedores distintos
        r = client.post("/api/hr/departments", headers=h, json={
            "name": "Expansión", "importance": "alta", "composition": "laboratorio", "n_agents": 4, "mix_providers": True})
        d = r.json()
        assert r.status_code == 201 and len(d["agents"]) == 4 and all(a["is_maverick"] for a in d["agents"])
        assert len({models.get(a["model_id"]) or a["model_id"] for a in d["agents"]}) >= 3
        r = client.post("/api/hr/departments", headers=h, json={"name": "Compras", "n_agents": 2, "mix_providers": False})
        assert [a["archetype"] for a in r.json()["agents"]] == ["analista", "disruptivo"]


def _run_dept(client, h, slug, title="Desafío", prompt="Necesitamos una solución concreta para esto"):
    dept = next(d for d in client.get("/api/hr/departments", headers=h).json() if d["slug"] == slug)
    cid = client.post("/api/challenges", headers=h, json={"title": title, "prompt": prompt, "department_ids": [dept["id"]],
                                                         "simulation": True}).json()["id"]
    asyncio.run(run_challenge(cid))
    return client.get(f"/api/challenges/{cid}", headers=h).json()


def test_deliverables_sheet_report_and_download():
    from openpyxl import load_workbook

    from app import deliverables as dl

    with TestClient(app) as client:
        h, _ = auth(client)
        c = _run_dept(client, h, "finanzas", "Precio de Ganga")
        assert len(c["deliverables"]) == 1
        d = c["deliverables"][0]
        assert d["status"] == "propuesto" and d["kind"] == "hoja" and d["files"] == []  # nada sin aprobar
        r = client.post(f"/api/deliverables/{d['id']}/approve", headers=h, json={"instructions": "Precios en euros"})
        assert r.json()["status"] == "aprobado"
        assert dl.claim() == d["id"]
        asyncio.run(dl.generate(d["id"]))
        d = client.get(f"/api/deliverables/{d['id']}", headers=h).json()
        assert d["status"] == "listo", d["error"]
        names = [f["name"] for f in d["files"]]
        xlsx = next(n for n in names if n.endswith(".xlsx"))
        assert any(n.endswith(".docx") for n in names) and d["preview"]["sheets"]
        wb = load_workbook(dl.file_path(d["id"], xlsx))
        assert wb["Proyección"]["C2"].value == "=B2*Supuestos!B2"  # las fórmulas se conservan
        # descarga con enlace firmado y sin cabecera de sesión
        url = client.post(f"/api/deliverables/{d['id']}/files/{xlsx}/link", headers=h).json()["url"]
        assert client.get(url).status_code == 200
        assert client.get(url[:-3] + "xxx").status_code == 403
        assert client.post(f"/api/deliverables/{d['id']}/files/..%2Fsecret_key/link", headers=h).status_code in (404, 405, 422)
        assert dl.file_path(d["id"], "../../secret_key") is None

        # Cambiar a informe y regenerar
        client.post(f"/api/deliverables/{d['id']}/approve", headers=h, json={"kind": "informe"})
        dl.claim()
        asyncio.run(dl.generate(d["id"]))
        d = client.get(f"/api/deliverables/{d['id']}", headers=h).json()
        assert d["status"] == "listo" and "Resumen ejecutivo" in d["content_md"]


def test_deliverable_code_pull_request(monkeypatch):
    import json

    import httpx

    from app import deliverables as dl
    from app.models import ApiKey, Project
    from app.security import encrypt_secret

    calls = []

    def handler(req: httpx.Request):
        u = str(req.url)
        calls.append((req.method, u))
        if u.endswith("/repos/yo/app"):
            return httpx.Response(200, json={"default_branch": "main"})
        if "/commits/main" in u:
            return httpx.Response(200, json={"sha": "abc", "commit": {"tree": {"sha": "t0"}}})
        if "raw.githubusercontent.com" in u:
            return httpx.Response(200, text="# App\n")
        if u.endswith("/git/blobs"):
            return httpx.Response(201, json={"sha": "b1"})
        if u.endswith("/git/trees"):
            return httpx.Response(201, json={"sha": "t1"})
        if u.endswith("/git/commits"):
            assert json.loads(req.content)["parents"] == ["abc"]
            return httpx.Response(201, json={"sha": "c1"})
        if u.endswith("/git/refs"):
            assert json.loads(req.content)["ref"].startswith("refs/heads/miempresa/")  # nunca la rama principal
            return httpx.Response(201, json={})
        if u.endswith("/pulls"):
            return httpx.Response(201, json={"html_url": "https://github.com/yo/app/pull/7"})
        return httpx.Response(404)

    real = httpx.AsyncClient

    class Fake(real):
        def __init__(self, *a, **k):
            k["transport"] = httpx.MockTransport(handler)
            super().__init__(*a, **k)

    monkeypatch.setattr(dl.httpx, "AsyncClient", Fake)
    with session_scope() as db:
        db.add(ApiKey(name="gh", provider="github", encrypted_value=encrypt_secret("ghp_x"), last4="x"))
        pr = Project(name="App", repo_full_name="yo/app", file_tree="README.md\nsrc/main.py", knowledge="Una app")
        db.add(pr)
        db.flush()
        pid = pr.id
    with TestClient(app) as client:
        h, _ = auth(client)
        dept = next(d for d in client.get("/api/hr/departments", headers=h).json() if d["slug"] == "programacion")
        cid = client.post("/api/challenges", headers=h, json={"title": "Bug", "prompt": "Arreglar el login", "project_ids": [pid],
                                                             "department_ids": [dept["id"]], "simulation": True}).json()["id"]
        asyncio.run(run_challenge(cid))
        d = client.get(f"/api/challenges/{cid}", headers=h).json()["deliverables"][0]
        assert d["kind"] == "codigo" and d["project"]["repo"] == "yo/app" and "Pull Request" in d["plan"]
        client.post(f"/api/deliverables/{d['id']}/approve", headers=h, json={})
        # en simulación no se abre PR de verdad: se prueba la función directamente
        dl.claim()
        asyncio.run(dl.generate(d["id"]))
        d = client.get(f"/api/deliverables/{d['id']}", headers=h).json()
        assert d["status"] == "listo", d["error"]
        assert d["preview"]["files"][0]["path"] == "docs/MIEMPRESA.md" and "codigo.zip" in [f["name"] for f in d["files"]]
    head = asyncio.run(dl._gh_head("yo/app", "ghp_x"))
    branch, url = asyncio.run(dl._gh_pull_request("yo/app", "ghp_x", head,
                                                  [{"path": "a.py", "action": "crear", "content": "x=1"}], "T", "B", 1))
    assert url.endswith("/pull/7") and branch.startswith("miempresa/")
    assert not any("/git/refs/heads/main" in u for _, u in calls)
