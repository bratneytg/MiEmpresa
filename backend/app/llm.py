"""Proveedores de modelos: Anthropic, cualquier API compatible con OpenAI, y simulación (gratis)."""
from __future__ import annotations

import asyncio
import json
import random
import re
from dataclasses import dataclass
from typing import Any, Callable

import httpx

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


class LLMError(Exception):
    pass


@dataclass
class LLMResult:
    text: str
    tokens_in: int
    tokens_out: int


@dataclass
class ModelSpec:
    provider: str
    model_name: str
    base_url: str
    max_tokens: int
    price_in: float
    price_out: float
    label: str

    def cost(self, tin: int, tout: int) -> float:
        return (tin * self.price_in + tout * self.price_out) / 1_000_000


_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=15.0))
    return _client


async def _post_with_retries(url: str, headers: dict, body: dict) -> httpx.Response:
    delay = 2.0
    for attempt in range(5):
        try:
            resp = await client().post(url, headers=headers, json=body)
        except httpx.TransportError as exc:
            if attempt == 4:
                raise LLMError(f"Error de red con el proveedor: {exc}") from exc
        else:
            if resp.status_code not in RETRY_STATUS:
                return resp
            if attempt == 4:
                return resp
            retry_after = resp.headers.get("retry-after")
            if retry_after and retry_after.replace(".", "", 1).isdigit():
                delay = max(delay, float(retry_after))
        await asyncio.sleep(delay + random.random())
        delay = min(delay * 2, 30)
    raise LLMError("Sin respuesta del proveedor")


async def _anthropic(spec: ModelSpec, key: str, system: str, user: str, temperature: float | None,
                     max_tokens: int) -> LLMResult:
    headers = {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION, "content-type": "application/json"}
    body: dict[str, Any] = {
        "model": spec.model_name,
        "max_tokens": max_tokens,
        # El prompt de sistema se reutiliza entre llamadas: se marca para caché y abarata la entrada.
        "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": user}],
    }
    if temperature is not None:
        body["temperature"] = temperature
    url = (spec.base_url.rstrip("/") + "/v1/messages") if spec.base_url else ANTHROPIC_URL
    resp = await _post_with_retries(url, headers, body)
    if resp.status_code == 400 and "temperature" in resp.text and "temperature" in body:
        body.pop("temperature")
        resp = await _post_with_retries(url, headers, body)
    if resp.status_code >= 400:
        raise LLMError(f"Anthropic {resp.status_code}: {_short(resp.text)}")
    data = resp.json()
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    usage = data.get("usage", {})
    tin = (usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0)
           + usage.get("cache_read_input_tokens", 0))
    return LLMResult(text, tin, usage.get("output_tokens", 0))


async def _openai_compatible(spec: ModelSpec, key: str | None, system: str, user: str,
                             temperature: float | None, max_tokens: int) -> LLMResult:
    if not spec.base_url:
        raise LLMError("El modelo compatible con OpenAI necesita una URL base (p. ej. https://api.openai.com/v1)")
    headers = {"content-type": "application/json"}
    if key:
        headers["authorization"] = f"Bearer {key}"
    body: dict[str, Any] = {
        "model": spec.model_name,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    if temperature is not None:
        body["temperature"] = temperature
    resp = await _post_with_retries(spec.base_url.rstrip("/") + "/chat/completions", headers, body)
    if resp.status_code >= 400:
        raise LLMError(f"Proveedor {resp.status_code}: {_short(resp.text)}")
    data = resp.json()
    text = data["choices"][0]["message"].get("content") or ""
    usage = data.get("usage", {})
    return LLMResult(text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))


async def complete(spec: ModelSpec, key: str | None, system: str, user: str, *, temperature: float | None,
                   simulate: Callable[[], dict]) -> LLMResult:
    max_tokens = spec.max_tokens or 1500
    if spec.provider == "simulacion":
        await asyncio.sleep(random.uniform(0.4, 1.4))
        text = json.dumps(simulate(), ensure_ascii=False)
        return LLMResult(text, len(system + user) // 4, len(text) // 4)
    if spec.provider == "anthropic":
        if not key:
            raise LLMError(f"No hay API key de Anthropic para «{spec.label}». Añádela en RRHH → Claves API.")
        return await _anthropic(spec, key, system, user, temperature, max_tokens)
    if spec.provider == "openai_compatible":
        return await _openai_compatible(spec, key, system, user, temperature, max_tokens)
    raise LLMError(f"Proveedor desconocido: {spec.provider}")


def extract_json(text: str) -> dict:
    """Extrae el primer objeto JSON de la respuesta, tolerando ```json ... ``` y texto alrededor."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    if start == -1:
        raise ValueError("La respuesta no contiene JSON")
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("JSON incompleto en la respuesta")


def _short(s: str, n: int = 300) -> str:
    return s if len(s) <= n else s[:n] + "…"
