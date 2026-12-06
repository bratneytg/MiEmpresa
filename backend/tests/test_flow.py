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
        assert len(ov["departments"]) == 9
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
